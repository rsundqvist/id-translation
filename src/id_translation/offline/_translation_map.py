from collections.abc import Iterator, Mapping, Sequence
from copy import copy
from typing import TYPE_CHECKING, Any, Generic, Self

from rics.collections.dicts import InheritedKeysDict

from .._utils import add_hints, type_name
from ..transform.types import Transformer
from ..types import HasSources, IdType, NameToSource, NameType, SourceType
from ._format import Format
from ._format_applier import FormatApplier
from ._magic_dict import MagicDict
from .types import FormatType, PlaceholderTranslations, SourcePlaceholderTranslations

if TYPE_CHECKING:
    import pandas


class TranslationMap(
    Generic[NameType, SourceType, IdType],
    HasSources[SourceType],
    Mapping[NameType | SourceType, MagicDict[IdType]],
):
    """Storage class for fetched translations.

    .. hint::

       Use :meth:`~id_translation.offline.TranslationMap.to_dicts` to convert to native types.

    Args:
        source_translations: Fetched translations ``{source: PlaceholderTranslations}``.
        name_to_source: Mappings ``{name: source}``, but may be overridden by the user.
        fmt: A :class:`~id_translation.offline.Format` specification for translations.
        default_fmt: Alternative format specification to use instead of `fmt` for fallback translation.
        default_fmt_placeholders: Per-source default placeholder values.
        enable_uuid_heuristics: Improves matching when :py:class:`~uuid.UUID`-like IDs are in use.
        transformers: A dict ``{source: transformer}`` of initialized
            :class:`~id_translation.transform.types.Transformer` instances.

    Examples:
        Usually created by :meth:`Translator.fetch() <id_translation.Translator.fetch>`.

        ..
           # Hidden setup code
           >>> from id_translation import Translator
           >>> from id_translation.fetching import MemoryFetcher
           >>> translation_data = {
           ...     "animals": {"id": [0, 1, 2], "name": ["Tarzan", "Morris", "Simba"]},
           ...     "people": {"id": [1999, 1991], "name": ["Sofia", "Richard"]},
           ... }
           >>> translator = Translator(MemoryFetcher(translation_data))

        >>> translation_map = translator.fetch()
        >>> translation_map
        TranslationMap('animals': 3 IDs, 'people': 2 IDs)

        **Convert to finished translations.**

        * :meth:`~id_translation.offline.TranslationMap.to_translations` → ``{source: MagicDict}``, where a
          :class:`~id_translation.offline.MagicDict` is similar to a regular ``dict[IdType, str]``-type dict.

        >>> people = translation_map.to_translations()["people"]
        >>> people
        {1999: '1999:Sofia', 1991: '1991:Richard'}

        .. warning::

           The :class:`~id_translation.offline.MagicDict` class is used internally and has a few important
           differences from the built-in type. Please refer to the :class:`~id_translation.offline.MagicDict` class
           documentation for details.

        To convert a :class:`~id_translation.offline.MagicDict` to a regular ``dict``, simply use the dict
        constructor:

        >>> dict(people)
        {1999: '1999:Sofia', 1991: '1991:Richard'}

        **Convert to raw translation data.**

        * :meth:`~id_translation.offline.TranslationMap.to_pandas` → ``{source: DataFrame}``
        * :meth:`~id_translation.offline.TranslationMap.to_dicts` → ``{source: {placeholder: [values...]}}``

        >>> translation_map.to_dicts()["people"]
        {'id': [1999, 1991], 'name': ['Sofia', 'Richard']}
    """

    def __init__(
        self,
        source_translations: SourcePlaceholderTranslations[SourceType],
        *,
        fmt: FormatType = Format.DEFAULT,
        default_fmt: FormatType = Format.DEFAULT_FAILED,
        name_to_source: NameToSource[NameType, SourceType] | None = None,
        default_fmt_placeholders: InheritedKeysDict[SourceType, str, Any] | None = None,
        enable_uuid_heuristics: bool = False,
        transformers: Mapping[SourceType, Transformer[IdType]] | None = None,
    ) -> None:
        self.fmt = Format.parse(fmt)
        self.default_fmt = Format.parse(default_fmt)
        self.default_fmt_placeholders = default_fmt_placeholders or InheritedKeysDict.make({})

        transformers = transformers or {}
        self._format_appliers: dict[SourceType, FormatApplier[NameType, SourceType, IdType]] = {
            source: FormatApplier(translations, transformer=transformers.get(source))
            for source, translations in source_translations.items()
        }
        self._names_and_sources: dict[NameType | SourceType, None] = {}  # Not a set: iteration order.
        self.name_to_source = name_to_source or {}

        self._reverse_mode: bool = False
        self.enable_uuid_heuristics = enable_uuid_heuristics

    def to_dicts(self) -> dict[SourceType, dict[str, Sequence[Any]]]:
        """Get the underlying data used for translations as dicts.

        This is equivalent using :meth:`~id_translation.offline.TranslationMap.to_pandas`, then calling
        ``DataFrame.to_dict(orient='list')`` on each frame.

        Returns:
            A dict ``{source: {placeholder: [values...]}}``.
        """
        return {applier.source: applier.to_dict() for applier in self._format_appliers.values()}

    def _extract_translations(self) -> SourcePlaceholderTranslations[SourceType]:
        return {source: applier._translations for source, applier in self._format_appliers.items()}

    def _set_transformers(self, transformers: Mapping[SourceType, Transformer[IdType]]) -> None:
        for source, applier in self._format_appliers.items():
            applier._transformer = transformers.get(source)

    def to_pandas(self) -> dict[SourceType, "pandas.DataFrame"]:
        """Get the underlying data used for translations as :class:`pandas.DataFrame`.

        Returns:
            A dict ``{source: DataFrame}``.
        """
        return {applier.source: applier.to_pandas() for applier in self._format_appliers.values()}

    def to_translations(self, fmt: FormatType | None = None) -> dict[SourceType, MagicDict[IdType]]:
        """Create translations for all sources.

        Returned values are of type :class:`~id_translation.offline.MagicDict`. To convert to regular built-in dicts,
        run

        .. code-block::

           translations = translation_map.to_translations()
           as_regular_dicts = {
              source: dict(magic)
              for source, magic in translations.items()
           }

        on the returned dict-of-magic-dicts.

        Args:
            fmt: :class:`~id_translation.offline.Format` to use. If ``None``, fall back to init format.

        Returns:
            A dict of translations ``{source: MagicDict}``.
        """
        return {source: self._apply(source, fmt, None, name_or_source=source) for source in self.sources}

    @classmethod
    def from_pandas(
        cls,
        frames: dict[SourceType, "pandas.DataFrame"],
        fmt: FormatType = Format.DEFAULT,
        *,
        default_fmt: FormatType = Format.DEFAULT_FAILED,
    ) -> Self:
        """Create a new instance from a :class:`pandas.DataFrame` dict.

        Args:
            frames: A dict ``{source: DataFrame}``.
            fmt: A :class:`~id_translation.offline.Format` specification for translations.
            default_fmt: Alternative format specification to use instead of `fmt` for fallback translation.

        Returns:
            A new ``TranslationMap``.
        """
        source_translations = {
            source: PlaceholderTranslations.from_dataframe(source, frame) for source, frame in frames.items()
        }
        return cls(source_translations, fmt=fmt, default_fmt=default_fmt)

    def apply(
        self,
        name_or_source: NameType | SourceType,
        fmt: FormatType | None = None,
        *,
        default_fmt: FormatType | None = None,
    ) -> MagicDict[IdType]:
        """Create translations for a given name or source.

        Args:
            name_or_source: A name or source to translate.
            fmt: :class:`~id_translation.offline.Format` to use. If ``None``, fall back to init format.
            default_fmt: Alternative format for default translation. If ``None``, fall back to the init `default_fmt`.

        Returns:
            Translations for `name` as a dict ``{id: translation}``.

        Raises:
            KeyError: If trying to translate `name` which is not known.

        Notes:
             This method is called by ``__getitem__``.
        """
        source = self.name_to_source.get(name_or_source, name_or_source)  # type: ignore
        return self._apply(source, fmt, default_fmt, name_or_source=name_or_source)

    def _apply(
        self,
        source: SourceType,
        fmt: FormatType | None,
        default_fmt: FormatType | None,
        *,
        name_or_source: NameType | SourceType,
    ) -> MagicDict[IdType]:
        fmt = self._fmt if fmt is None else Format.parse(fmt)
        default_fmt = self._default_fmt if default_fmt is None else Format.parse(default_fmt)
        applier = self._format_appliers[source]

        try:
            translations = applier.apply(
                fmt,
                default_fmt=default_fmt,
                default_fmt_placeholders=self.default_fmt_placeholders.get(source),
                enable_uuid_heuristics=self.enable_uuid_heuristics,
            )
        except Exception as e:
            e.add_note(f"{name_or_source=}")
            e.add_note(f"{source=}")
            raise

        if not self.reverse_mode:
            return translations

        return MagicDict(
            _reverse(translations, source),  # type: ignore[arg-type]
            default_value=default_fmt.fstring(positional=True),
            enable_uuid_heuristics=False,
        )

    @property
    def names(self) -> list[NameType]:
        """Return names that can be translated."""
        return list(self.name_to_source)

    @property
    def sources(self) -> list[SourceType]:
        return list(self._format_appliers)

    @property
    def placeholders(self) -> dict[SourceType, list[str]]:
        return {applier.source: applier.placeholders for applier in self._format_appliers.values()}

    @property
    def len_per_source(self) -> dict[SourceType, int]:
        """Number of IDs per :attr:`source <id_translation.offline.TranslationMap.sources>`."""
        return {applier.source: len(applier) for applier in self._format_appliers.values()}

    @property
    def name_to_source(self) -> NameToSource[NameType, SourceType]:
        """Return name-to-source mapping."""
        return dict(self._name_to_source)

    @name_to_source.setter
    def name_to_source(self, value: NameToSource[NameType, SourceType]) -> None:
        self._name_to_source: NameToSource[NameType, SourceType] = value
        self._names_and_sources = dict.fromkeys([*value, *self._format_appliers])

    @property
    def fmt(self) -> Format:
        """Return the translation format."""
        return self._fmt

    @fmt.setter
    def fmt(self, value: FormatType) -> None:
        self._fmt = Format.parse(value)

    @property
    def default_fmt(self) -> Format:
        """Return the format specification to use instead of :attr:`~id_translation.offline.TranslationMap.fmt` for fallback translation."""
        return self._default_fmt

    @default_fmt.setter
    def default_fmt(self, value: FormatType) -> None:
        self._default_fmt = Format.parse(value)

    @property
    def default_fmt_placeholders(self) -> InheritedKeysDict[SourceType, str, Any]:
        """Return the default translations used for `default_fmt_placeholders` placeholders."""
        return self._default_fmt_placeholders

    @default_fmt_placeholders.setter
    def default_fmt_placeholders(self, value: InheritedKeysDict[SourceType, str, Any]) -> None:
        self._default_fmt_placeholders = InheritedKeysDict.make(value) if value else InheritedKeysDict()

    @property
    def reverse_mode(self) -> bool:
        """Return reversed mode status flag.

         If set, the mappings returned by :meth:`~id_translation.offline.TranslationMap.apply` (and therefore also
         ``__getitem__``) are reversed.

        Returns:
            Reversal status flag.
        """
        return self._reverse_mode

    @reverse_mode.setter
    def reverse_mode(self, value: bool) -> None:
        self._reverse_mode = value

    @property
    def enable_uuid_heuristics(self) -> bool:
        """Return automatic UUID mitigation status."""
        return self._enable_uuid_heuristics

    @enable_uuid_heuristics.setter
    def enable_uuid_heuristics(self, value: bool) -> None:
        self._enable_uuid_heuristics = value

    @property
    def transformers(self) -> dict[SourceType, Transformer[IdType]]:
        """Get a dict ``{source: transformer}`` of :class:`~id_translation.transform.types.Transformer` instances used by this ``TranslationMap``."""
        return {
            source: applier.transformer
            for source, applier in self._format_appliers.items()
            if applier.transformer is not None
        }

    def copy(self) -> Self:
        """Make a copy of this ``TranslationMap``."""
        return copy(self)

    def __getitem__(self, name_or_source: NameType | SourceType) -> MagicDict[IdType]:
        return self.apply(name_or_source)

    def __len__(self) -> int:
        return len(self._names_and_sources)

    def __iter__(self) -> Iterator[NameType | SourceType]:
        return iter(self._names_and_sources)

    def __bool__(self) -> bool:
        return bool(self._format_appliers)

    def __repr__(self) -> str:
        len_per_source = self.len_per_source
        order = sorted(len_per_source, key=len_per_source.__getitem__, reverse=True)
        sources = ", ".join(f"'{source}': {len_per_source[source]} IDs" for source in order)
        return f"{type_name(self, include_module=False)}({sources})"


def _reverse(translations: Mapping[IdType, str], source: Any) -> dict[str, IdType]:
    reversed_translations: dict[str, IdType] = {}
    duplicates = set()
    for idx, translation in translations.items():
        if translation in reversed_translations:
            duplicates.add(translation)
        reversed_translations[translation] = idx

    if duplicates:
        n_shown = 5
        shown = f" ({n_shown} of {len(duplicates)})" if len(duplicates) > n_shown else ""
        sample = sorted(duplicates)[:n_shown]
        exc = ValueError(f"Cannot reverse translations of {source=}; some belong to several IDs{shown}: {sample}.")
        add_hints(exc, "Use a fmt that makes each translation unique, such as one with '{id}'.")
        raise exc

    return reversed_translations
