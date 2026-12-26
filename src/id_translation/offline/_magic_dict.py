import logging
from collections.abc import Iterator, MutableMapping
from typing import Any
from uuid import UUID

from .. import _uuid_utils
from ..transform.types import Transformer
from ..types import IdType
from ._format import Format
from .types import TranslatedIds


class MagicDict(MutableMapping[IdType, str]):
    """Dictionary type for translated IDs.

    A ``dict``-like mapping that generates values for unknown keys from
    :attr:`~id_translation.offline.MagicDict.default_value`. With a `transformer`, looking up an unknown key may add an
    entry to :attr:`~id_translation.offline.MagicDict.real`.

    Args:
        real_translations: A dict holding :attr:`~id_translation.offline.MagicDict.real` translations.
        default_value: A string with exactly one or zero positional placeholders.
        enable_uuid_heuristics: Improves matching when :py:class:`~uuid.UUID`-like IDs are in use. Forcibly set to
            ``False`` if any of the `real_translations` are not ``UUID``-like.
        transformer: A :class:`~id_translation.transform.types.Transformer` instance. Its
            :meth:`~id_translation.transform.types.Transformer.update_translations` runs after the UUID heuristics.

    Examples:
        **Similarities with the built-in dict**

        >>> magic = MagicDict({1999: "Sofia", 1991: "Richard"})

        Iteration, equality (``__eq__``), and length are based on the
        :attr:`~id_translation.offline.MagicDict.real` values.

        >>> magic
        {1999: 'Sofia', 1991: 'Richard'}
        >>> len(magic)
        2
        >>> list(magic)
        [1999, 1991]
        >>> magic.real == magic
        True
        >>> magic == {1999: "Sofia"}  # Element missing
        False

        Casting to a regular ``dict`` removes all special handling.

        **Differences from the built-in dict**

        ``__getitem__`` and ``__contains__`` never miss a key, and ``get`` ignores its default.

        >>> magic[1999]
        'Sofia'
        >>> magic[2019]
        '<Failed: id=2019>'
        >>> magic.get(2019, "foo")  # doctest: +SKIP
        '<Failed: id=2019>'

        **ID translation heuristics**

        Special handling for :py:class:`uuid.UUID` and ``UUID``-like strings improve matching.

        >>> string_uuid = "550e8400-e29b-41d4-a716-446655440000"
        >>> magic = MagicDict(
        ...     {string_uuid: "Found!"},
        ...     enable_uuid_heuristics=True,
        ... )
        >>> magic
        {UUID('550e8400-e29b-41d4-a716-446655440000'): 'Found!'}

        With ``enable_uuid_heuristics=True``, keys are cast to :class:`uuid.UUID` when possible.

        >>> from uuid import UUID
        >>> magic[string_uuid], magic[UUID(string_uuid)]
        ('Found!', 'Found!')

        Keys that cannot be converted are left as-is.

        >>> magic["Hello"] = "World!"
        >>> magic["unknown"], magic["Hello"]
        ("<Failed: id='unknown'>", 'World!')

        See :class:`~id_translation.transform.types.Transformer` to customize matching further.
    """

    LOGGER = logging.getLogger(__package__).getChild("MagicDict")
    """Logger used by all instances."""

    def __init__(
        self,
        real_translations: TranslatedIds[IdType],
        default_value: str = Format(Format.DEFAULT_FAILED).fstring(positional=True),
        enable_uuid_heuristics: bool = False,
        transformer: Transformer[IdType] | None = None,
    ) -> None:
        if enable_uuid_heuristics and real_translations:
            real_translations, enable_uuid_heuristics = _try_stringify_many(real_translations)
        if transformer is not None:
            transformer.update_translations(real_translations)

        self._real: TranslatedIds[IdType] = real_translations
        self._default = self._verify_default_value(default_value)
        self._enable_uuid_heuristics = enable_uuid_heuristics
        self._transformer = transformer

    def get(self, key: IdType, /, _: Any = None) -> str:
        """Same as ``__getitem__``; the default is ignored."""
        return self[key]

    def real_get(self, key: IdType) -> str | None:
        """Get a real translation, or ``None``.

        Applies the same heuristics as ``__getitem__``, without falling back to
        :attr:`~id_translation.offline.MagicDict.default_value`. To bypass them, use
        :attr:`~id_translation.offline.MagicDict.real` directly; it may still hold entries added by transformers.
        """
        if key in self._real:
            return self._real[key]

        key = self._on_read(key)
        return self._real.get(key)

    def real_contains(self, key: IdType, /) -> bool:
        """Check if an actual translation exists using :meth:`~id_translation.offline.MagicDict.real_get`."""
        return self.real_get(key) is not None

    @property
    def real(self) -> dict[IdType, str]:
        """Returns the backing dict."""
        return self._real

    @property
    def enable_uuid_heuristics(self) -> bool:
        """``True`` when lookups cast ``UUID``-like keys before matching.

        Forcibly ``False`` when the `real_translations` are not ``UUID``-like. Joining against
        :attr:`~id_translation.offline.MagicDict.real` directly needs the same cast; try the exact key first, as
        :meth:`~id_translation.offline.MagicDict.real_get` does, since keys need not all be ``UUID``.
        """
        return self._enable_uuid_heuristics

    @property
    def default_value(self) -> str:
        """Return the string that unknown keys are formatted with."""
        return self._default

    def _try_stringify(self, key: IdType) -> Any:
        return _uuid_utils.try_cast_one(key) if self._enable_uuid_heuristics else key

    def __getitem__(self, key: IdType) -> str:
        value = self.real_get(key)
        return self.default_value.format(key) if value is None else value

    def __contains__(self, key: Any) -> bool:
        return True  # We can always render something with default_value.

    def _on_read(self, key: IdType) -> IdType:
        key = self._try_stringify(key)
        if self._transformer is not None and key not in self._real:
            self._transformer.try_add_missing_key(key, translations=self)
        return key

    def __setitem__(self, key: IdType, value: str) -> None:
        key = self._on_write(key)
        self._real[key] = value

    def __delitem__(self, key: IdType) -> None:
        key = self._on_write(key)
        del self._real[key]

    def _on_write(self, key: IdType) -> IdType:
        key = self._try_stringify(key)
        return key

    def __len__(self) -> int:
        return len(self._real)

    def __iter__(self) -> Iterator[IdType]:
        return iter(self._real)

    def __repr__(self) -> str:
        return repr(self._real)

    @classmethod
    def _verify_default_value(cls, default_value: str) -> str:
        for sample in "id", 0, UUID(int=0):
            try:
                default_value.format(sample)
                return default_value  # Formatting OK
            except KeyError as e:
                raise ValueError(f"Bad {default_value=}") from e
            except Exception:  # noqa: S110
                pass  # Attribute error, value error, etc. Happens naturally when the sample type is wrong.

        return default_value


def _try_stringify_many(real_translations: TranslatedIds[IdType]) -> tuple[TranslatedIds[IdType], bool]:
    original_ids = list(real_translations)
    if len(original_ids) == 0:
        return real_translations, True

    new_keys = _uuid_utils.try_cast_many(original_ids)
    if not isinstance(new_keys[0], UUID):
        return real_translations, False  # Keys are not UUID-like.

    uuid_translations = {uuid: real_translations[idx] for uuid, idx in zip(new_keys, original_ids, strict=True)}
    if len(real_translations) != len(uuid_translations):
        raise TypeError("Duplicate UUIDs found. Verify translation sources or set enable_uuid_heuristics=False.")

    return uuid_translations, True
