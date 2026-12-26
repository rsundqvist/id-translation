"""Functions which perform heuristics for score functions.

See Also:
    The :class:`~id_translation.mapping.HeuristicScore` class.
"""

import collections.abc as _abc
import logging
import re as _re
import typing as _t

from rics.misc import get_by_full_name as _get_by_full_name

from .. import logging as _logging

_NOUN_TRANSFORMER_CACHE: dict[str, _abc.Callable[[str], str]] = {}
PluralToSingularArg = bool | dict[str, str] | _abc.Callable[[str], str] | str


def like_database_table(
    name: str,
    tables: _abc.Iterable[str],
    context: _t.Any,  # noqa: ARG001
    /,
    *,
    plural_to_singular: PluralToSingularArg = True,
) -> tuple[str, list[str]]:
    """Normalize `name` and `tables` to appear as base-form nouns.

    Args:
        name: A name to find a translation source for.
        tables: Database tables used as possible translation sources.
        context: Ignored.
        plural_to_singular: Convert plural nouns to singular. A ``dict`` adds custom forms to the default
            :class:`~id_translation.mapping.heuristic_functions.NounTransformer`; a callable ``(str) -> str``, or its
            fully qualified name, replaces it. ``False`` disables.

    Returns:
        A tuple ``(normalized_name, normalized_table_names)``.

    See Also:
        * :func:`~id_translation.mapping.heuristic_functions.smurf_columns`

    Examples:
        Remove ID suffixes and convert a variety of plural forms to singular forms.

        >>> like_database_table("dog_id", ["dog", "dogs"], None)
        ('dog', ['dog', 'dog'])
        >>> like_database_table("city_ids", ["city", "cities"], None)
        ('city', ['city', 'city'])
        >>> like_database_table("CountryBitmask", ["Country", "COUNTRIES"], None)
        ('country', ['country', 'country'])

        Inputs are coerced to lower case.
    """
    to_singular = _get_noun_transformer(plural_to_singular)

    def _normalize_noun(noun: str) -> str:
        noun = noun.lower()
        noun = _strip_id_suffix(noun)
        noun = noun.replace("_", "")
        noun = noun.replace(".", "")
        noun = to_singular(noun)
        return noun

    return _normalize_noun(name), [_normalize_noun(t) for t in tables]


def smurf_columns(
    placeholder: str,
    columns: _abc.Iterable[str],
    table: str,
    /,
    *,
    plural_to_singular: PluralToSingularArg = False,
) -> set[str]:
    """Short-circuit `placeholder` to a matching smurf column.

    The smurf naming convention repeats the table name in column names, e.g. ``country.country_id``. Matching
    ``cities.city_name`` requires `plural_to_singular`. For ``placeholder="name"``, a column named like the
    singular-form table also matches.

    Args:
        placeholder: A :class:`~id_translation.offline.Format` placeholder.
        columns: The columns of a database table.
        table: The :attr:`source <id_translation.Translator.sources>` table the `columns` belong to.
        plural_to_singular: Convert plural nouns to singular. A ``dict`` adds custom forms to the default
            :class:`~id_translation.mapping.heuristic_functions.NounTransformer`; a callable ``(str) -> str``, or its
            fully qualified name, replaces it. ``False`` disables.

    Returns:
        A single-element set ``{column}`` if a match is found, otherwise an empty set.

    See Also:
        * :func:`~id_translation.mapping.heuristic_functions.short_circuit`
        * :func:`~id_translation.mapping.heuristic_functions.like_database_table`
        * :func:`~id_translation.mapping.heuristic_functions.value_fstring_alias`

    Examples:
        Default translation :class:`~id_translation.offline.Format` (``{id}:{name}``) placeholders.

        >>> smurf_columns("id", ["city_id", "city_name", "city"], "city")
        {'city_id'}

        Plural table names require ``plural_to_singular=True``.

        >>> smurf_columns(
        ...     "name", ["city_id", "city_name"], "cities", plural_to_singular=True
        ... )
        {'city_name'}

        Special handling for ``placeholder="name"`` when the table name is also a column.

        >>> smurf_columns("name", ["city_id", "city_name", "city"], "city")
        {'city'}

        No match returns an empty set.

        >>> smurf_columns("id", ["dog_id", "bestie_name"], "bad_dogs")
        set()

        Custom forms for irregular nouns.

        >>> smurf_columns(
        ...     "id", ["goose_id"], "geese", plural_to_singular={"geese": "goose"}
        ... )
        {'goose_id'}
    """
    to_singular = _get_noun_transformer(plural_to_singular)
    table = to_singular(table.lower())

    placeholder = placeholder.lower()
    by_lower: dict[str, str] = {}
    for column in columns:
        by_lower.setdefault(column.lower(), column)

    if placeholder == "name" and table in by_lower:
        return {by_lower[table]}

    smurf = f"{table}_{placeholder}"
    return {by_lower[smurf]} if smurf in by_lower else set()


def short_circuit(
    value: str,
    candidates: set[str],
    context: _t.Any,  # noqa: ARG001
    /,
    *,
    value_regex: str | _re.Pattern[str],
    target_candidate: str,
    task_id: int | None = None,
) -> set[str]:
    """Short-circuit `value` to the target candidate if the target and regex conditions are met.

    Args:
        value: A value to map.
        candidates: Candidates for `value`.
        context: Ignored.
        value_regex: A pattern matched against `value`. Case-insensitive by default.
        target_candidate: The candidate to short-circuit to.
        task_id: Used for logging.

    Returns:
        A single-element set ``{target_candidate}`` if it is in `candidates` and `value` matches `value_regex`,
        otherwise an empty set.

    Examples:
        Always match any bite victim-columns to the `humans` table (see the :ref:`translation-primer` page).

        >>> short_circuit(
        ...     "first_bite_victim",
        ...     {"humans", "animals"},
        ...     None,
        ...     value_regex=".*_bite_victim$",
        ...     target_candidate="humans",
        ... )
        {'humans'}
    """
    candidates = set(candidates)

    if target_candidate in candidates:
        pattern = _re.compile(value_regex, flags=_re.IGNORECASE) if isinstance(value_regex, str) else value_regex
        if pattern.match(value):
            return {target_candidate}

    if _logging.ENABLE_VERBOSE_LOGGING:
        logger = logging.getLogger(__name__).getChild(short_circuit.__name__)

        pattern = _re.compile(value_regex, flags=_re.IGNORECASE) if isinstance(value_regex, str) else value_regex
        if logger.isEnabledFor(logging.DEBUG):
            if target_candidate not in candidates:
                logger.debug(
                    f"Short-circuiting failed for {value=}: The {target_candidate=} is an input candidate.",
                    extra={"task_id": task_id},
                )
            else:
                logger.debug(
                    f"Short-circuiting failed for {value=}: Does not match {pattern=}.", extra={"task_id": task_id}
                )

    return set()


def force_lower_case(
    value: str,
    candidates: _abc.Iterable[str],
    context: _t.Any,  # noqa: ARG001
    /,
) -> tuple[str, list[str]]:
    """Force lower-case in `value` and `candidates`."""
    return value.lower(), [c.lower() for c in candidates]


def value_fstring_alias(
    value: str,
    candidates: _abc.Iterable[str],
    context: _t.Any,
    /,
    *,
    fstring: str,
    for_value: str | None = None,
    **kwargs: _t.Any,
) -> tuple[str, _abc.Iterable[str]]:
    """Return a value formatted by `fstring`.

    .. note::

       This function modifies the `value`. Candidates are always returned as-is.

    Args:
        value: An element to find matches for.
        candidates: Potential matches for `value`. Returned as given.
        context: Context in which the function is called.
        fstring: The format string. May use ``{value}`` and ``{context}`` as placeholders.
        for_value: If given, apply only when ``value == for_value``; `fstring` may then omit ``{value}``.
        **kwargs: Additional keyword placeholders in `fstring`.

    Returns:
        A tuple ``(formatted_value, candidates)``.

    Raises:
        ValueError: If `fstring` lacks ``{value}`` and `for_value` is not given.

    Examples:
        Keys ``{value}`` and ``{context}`` are always available.

        >>> value_fstring_alias("id", ["dog_id"], "dog", fstring="{context}_{value}")
        ('dog_id', ['dog_id'])

        For cases like this, :func:`~id_translation.mapping.heuristic_functions.smurf_columns` also handles
        ``table="dogs"``.
    """
    if not for_value and "{value}" not in fstring:
        # No longer a function of the value.
        raise ValueError(
            f"Invalid {fstring=} passed to value_fstring_alias(); does not contain {{value}}. "
            "To allow, the 'for_value' parameter must be given as well."
        )

    if for_value and value != for_value:
        return value, candidates

    return fstring.format(value=value, context=context, **kwargs), candidates


def candidate_fstring_alias(
    value: str,
    candidates: _abc.Iterable[str],
    context: _t.Any,
    /,
    *,
    fstring: str,
    **kwargs: _t.Any,
) -> tuple[str, _abc.Iterable[str]]:
    """Return candidates formatted by `fstring`.

    .. note::

       This function modifies the `candidates`. The `value` is always returned as-is.

    Args:
        value: An element to find matches for. Returned as given.
        candidates: Potential matches for `value`.
        context: Context in which the function is called.
        fstring: The format string. May use ``{value}``, ``{context}`` and ``{candidate}`` as placeholders.
        **kwargs: Additional keyword placeholders in `fstring`.

    Returns:
        A tuple ``(value, formatted_candidates)``.

    Raises:
        ValueError: If `fstring` lacks ``{candidate}``.
    """
    if "{candidate}" not in fstring:
        raise ValueError(f"Invalid {fstring=} passed to candidate_fstring_alias(); does not contain {{candidate}}.")

    return value, [fstring.format(value=value, candidate=c, context=context, **kwargs) for c in candidates]


def _strip_id_suffix(string: str) -> str:
    for suffix in "id", "ids", "bitmask":
        sz = len(suffix)
        if len(string) > sz and string.endswith(suffix):
            string = string[:-sz]

    string = string.removesuffix("_")

    return string


class NounTransformer:
    """Naive utility class for transforming nouns to singular form.

    Suffix heuristics for nouns used as database table names. Breaks on nouns that are already singular, or are not
    trivially convertible (see
    :attr:`~id_translation.mapping.heuristic_functions.NounTransformer.PLURAL_TO_SINGULAR_SUFFIXES`).

    .. note::
       For complex cases, consider a language-processing framework such as
       `inflect (PyPI) <https://pypi.org/project/inflect/>`_ instead.

    .. note::
       Matching is case-sensitive and every built-in form is lowercase; lowercase the input first.

    A callable ``(str) -> str``, or its fully qualified name, replaces this class in any function with a
    `plural_to_singular` argument. The name is resolved with :func:`rics.misc.get_by_full_name`, then cached.

    .. code-block:: python

       def my_transform(plural: str) -> str:
           import inflect

           p = inflect.engine()
           return p.singular_noun(plural)


       smurf_columns(..., plural_to_singular="__main__.my_transform")

    Args:
        custom: Extra plural-to-singular overrides, checked first. Unlike
            :attr:`~id_translation.mapping.heuristic_functions.NounTransformer.DEFAULTS`, these are matched exactly
            rather than as a suffix, so ``{"men": "man"}`` does not also rewrite ``"abdomen"``.

    Notes:
        Not a :class:`~id_translation.transform.types.Transformer`, in spite of the name.

    Examples:
        >>> nt = NounTransformer(custom={"geese": "goose"})
        >>> nt("city"), nt("cities")
        ('city', 'city')
        >>> nt("country"), nt("countries")
        ('country', 'country')
        >>> nt("geese"), nt("goose"), nt("species")
        ('goose', 'goose', 'species')

        May break when given a noun that is already singular.

        >>> nt("bus"), nt("news")
        ('bu', 'new')
    """

    DEFAULTS: _t.ClassVar[dict[str, str]] = {
        "species": "species",
        # Regular, but "-se" singulars pluralize like "-s" ones (phases/irises): no suffix rule can tell them apart.
        "phases": "phase",
        "exercises": "exercise",
    }
    """Built-in plural-to-singular overrides.

    Matched as a suffix, so compound nouns like ``"user_phases"`` are covered too. Checked before
    :attr:`~id_translation.mapping.heuristic_functions.NounTransformer.PLURAL_TO_SINGULAR_SUFFIXES`.
    """

    # https://wordtoolbox.com/nouns-ending-with/<letter-combination>
    PLURAL_TO_SINGULAR_SUFFIXES: _t.ClassVar[tuple[tuple[str, str], ...]] = (
        ("ies", "y"),  # cit[ies] -> cit[y]
        ("ives", "ife"),  # l[ives] -> l[ife]
        ("ves", "f"),  # hal[ves] -> hal[f]
        ("oes", "o"),  # tomat[oes] -> tomat[o]
        ("hes", "h"),  # has[hes] -> has[h]
        ("ses", "s"),  # iri[ses] -> iri[s]
        ("xes", "x"),  # bo[xes] -> bo[x]
        ("s", ""),  # catch-all
    )
    """Plural-to-singular suffix mappings."""

    def __init__(self, custom: dict[str, str] | None = None) -> None:
        self._custom = dict(custom or {})

    def __call__(self, noun: str) -> str:
        """Convert to singular form."""
        singular = self._custom.get(noun)
        if singular is not None:
            return singular

        if any(noun == suffix for suffix, _ in self.PLURAL_TO_SINGULAR_SUFFIXES):
            return noun  # A bare suffix has no stem to singularize.

        for suffix, replacement in (*self.DEFAULTS.items(), *self.PLURAL_TO_SINGULAR_SUFFIXES):
            if noun.endswith(suffix):
                return noun.removesuffix(suffix) + replacement

        return noun


def _get_noun_transformer(plural_to_singular: PluralToSingularArg) -> _abc.Callable[[str], str]:
    if plural_to_singular is False:
        return lambda noun: noun

    if isinstance(plural_to_singular, str):
        if (transformer := _NOUN_TRANSFORMER_CACHE.get(plural_to_singular)) is not None:
            return transformer

        transformer = _get_by_full_name(plural_to_singular)
        _NOUN_TRANSFORMER_CACHE[plural_to_singular] = transformer
        return transformer  # type: ignore[no-any-return]

    if callable(plural_to_singular):
        return plural_to_singular

    if plural_to_singular is True:
        plural_to_singular = {}
    return NounTransformer(plural_to_singular)
