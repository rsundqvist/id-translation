from collections.abc import Iterable, Mapping
from typing import Any, Literal, Self

from .._utils import type_name
from .parse_format_string import Element, get_elements
from .types import PlaceholderAttributes, PlaceholdersTuple


class Format:
    """Format specification for translation strings.

    Translation formats are similar to regular f-strings, with two important exceptions:

    1. Positional placeholders (``'{}'``) are not allowed; use ``'{placeholder-name}'``.
    2. Placeholders in ``'[]'`` form an optional element, rendered only if all of its placeholders are defined, and
       without the brackets. A block without placeholders is literal text, brackets included.

    .. hint::

       Double a bracket to render it literally, like ``'{{'`` and ``'}}'`` in plain f-strings.

    Args:
        fmt: A translation fstring.

    Examples:
        **Basic usage**

        >>> Format(Format.DEFAULT)
        Format('{id}:{name}')
        >>> Format(Format.DEFAULT).fstring().format(id=1, name="First")
        '1:First'

        Rather than :meth:`Format.fstring <id_translation.offline.Format.fstring>` and :py:meth:`str.format`, apply a
        format through :meth:`Format.format <id_translation.offline.Format.format>`...

        >>> fmt = Format(Format.DEFAULT_FAILED)
        >>> fmt.format(id=1, name="First")

        ...or just ``Format.__call__()``.

        >>> fmt(id=1, name="First")
        '<Failed: id=1>'

        Both use as many placeholders as possible, and ignore unknown ones.

        >>> fmt = Format(Format.DEFAULT)
        >>> fmt.placeholders
        ('id', 'name')
        >>> fmt(id=1, name="First")
        '1:First'
        >>> fmt(id=1, name="First", unknown=20.19)
        '1:First'

        **Optional placeholders**

        A format string using literal square brackets and an optional element.

        >>> from id_translation.offline import Format
        >>> fmt = Format("{id}:[[{name}]][, nice={is_nice}]")

        Without arguments, :meth:`~id_translation.offline.Format.fstring` returns only the required placeholders...

        >>> fmt.fstring()
        '{id}:[{name}]'
        >>> fmt(id=0, name="Tarzan")
        '0:[Tarzan]'

        ...but :attr:`~id_translation.offline.Format.placeholders` lists all of them, required and optional:

        >>> fmt.placeholders
        ('id', 'name', 'is_nice')
        >>> fmt(id=1, name="Morris", is_nice=True)
        '1:[Morris], nice=True'

    The :class:`~id_translation.Translator` adds optional placeholders that the source has.

    .. note::
       Python format specifications and conversions are preserved, which helps with long values such as UUIDs.

    >>> from uuid import UUID
    >>> uuid = UUID("550e8400-e29b-41d4-a716-446655440000")

    Convert to string and truncate to eight characters.

    >>> Format("{id!s:.8}:{name!r}").format(id=uuid, name="Sofia")
    "550e8400:'Sofia'"

    See the official :py:ref:`formatspec` documentation for details.
    """

    DEFAULT: Literal["{id}:{name}"] = "{id}:{name}"
    """Default translation format."""

    DEFAULT_FAILED: Literal["<Failed: id={id!r}>"] = "<Failed: id={id!r}>"
    """Default format for missing IDs."""

    def __init__(self, fmt: str) -> None:
        self._fmt = fmt
        self._elements: list[Element] = get_elements(fmt)

    def format(self, **placeholders: Any) -> str:
        """Apply the format.

        Args:
            **placeholders: Values to format with.

        Returns:
            The formatted string.
        """
        return self.fstring(placeholders, positional=False).format_map(placeholders)

    __call__ = format

    def fstring(self, placeholders: Iterable[str] | None = None, *, positional: bool = False) -> str:
        """Create a format string for the given placeholders.

        Args:
            placeholders: Keys to keep. Default is :attr:`~id_translation.offline.Format.required_placeholders`.
            positional: If ``True``, remove names to return a positional fstring.

        Returns:
            An fstring without the optional elements that `placeholders` does not cover.

        Raises:
            KeyError: If required placeholders are missing.
        """
        keys = () if placeholders is None else tuple(placeholders)  # Read once; an iterator would run dry.
        keys = keys or tuple(self.required_placeholders)
        missing_required_placeholders = set(self.required_placeholders).difference(keys)
        if missing_required_placeholders:
            raise KeyError(f"Required key(s) {missing_required_placeholders} missing from placeholders={keys}.")

        return self._make_fstring(keys, positional=positional)

    def _make_fstring(self, placeholders: Iterable[str], positional: bool) -> str:
        def predicate(e: Element) -> bool:
            return e.required or set(placeholders).issuperset(e.placeholders)

        return "".join(e.positional_part if positional else e.part for e in filter(predicate, self._elements))

    def partial(self, defaults: Mapping[str, Any]) -> Self:
        """Substitute values for some placeholders.

        Args:
            defaults: Values ``{placeholder: value}`` to substitute. Other placeholders are left as is.

        Returns:
            A new ``Format`` with `defaults` substituted.
        """
        new_fmt = Element.parse_block(self._fmt, defaults=defaults).parsed_block
        cls = type(self)
        return cls(new_fmt)

    @classmethod
    def parse(cls, fmt: str | Self) -> Self:
        """Parse a format.

        Args:
            fmt: A ``str`` or ``Format`` instance.

        Returns:
            A ``Format`` instance.

        Raises:
            TypeError: If `fmt` is neither.
        """
        if isinstance(fmt, str):
            return cls(fmt)
        if isinstance(fmt, Format):
            return fmt
        raise TypeError(f"Bad fmt of type {type_name(fmt)}; expected a str or Format.")

    @property
    def placeholders(self) -> PlaceholdersTuple:
        """All placeholders in the order in which they appear."""
        return self._extract_placeholders(self._elements)

    @property
    def placeholder_attributes(self) -> PlaceholderAttributes:
        """Attribute access paths per placeholder.

        .. note::

           Includes indexing operations. See the :ref:`🚀 examples page <orm_example>` for usage.

        Returns:
            A dict ``{placeholder: {attribute, ...}}``.

        Examples:
            Basic attribute access.

            >>> fmt = "{id}:{name} | {id.__class__} | {name.__class__.does_not_exist}"
            >>> Format(fmt).placeholder_attributes
            {'id': {'__class__'}, 'name': {'__class__.does_not_exist'}}

            Attributes are not validated; ``does_not_exist`` raises :class:`AttributeError` when translations are made.

            Nested attributes and mixed indexing.

            >>> fmt = "{user.name.first} {user.address[zip]} {items[0].name}"
            >>> {k: sorted(v) for k, v in Format(fmt).placeholder_attributes.items()}
            {'user': ['address[zip]', 'name.first'], 'items': ['[0].name']}

            Multiple indexes and deeper nesting.

            >>> fmt = "{a[0][1]} {b.c[2].d}"
            >>> {k: sorted(v) for k, v in Format(fmt).placeholder_attributes.items()}
            {'a': ['[0][1]'], 'b': ['c[2].d']}

            Indexing the placeholder itself adds a level to the attribute path.
        """
        rv: PlaceholderAttributes = {}
        for e in self._elements:
            for placeholder, attribute in e.placeholder_attributes:
                rv.setdefault(placeholder, set()).add(attribute)
        return rv

    @property
    def required_placeholders(self) -> PlaceholdersTuple:
        """All required placeholders in the order in which they appear."""
        return self._extract_placeholders(filter(lambda e: e.required, self._elements))

    @property
    def optional_placeholders(self) -> PlaceholdersTuple:  # pragma: no cover
        """All optional placeholders in the order in which they appear."""
        return self._extract_placeholders(filter(lambda e: not e.required, self._elements))

    @staticmethod
    def _extract_placeholders(elements: Iterable[Element]) -> PlaceholdersTuple:
        ans = []
        for e in elements:
            ans.extend(e.placeholders)
        return tuple(ans)

    def __repr__(self) -> str:
        return f"{type_name(self, include_module=False)}({self._fmt!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Format):
            return NotImplemented
        return self._fmt == other._fmt

    def __hash__(self) -> int:
        return hash((Format, self._fmt))
