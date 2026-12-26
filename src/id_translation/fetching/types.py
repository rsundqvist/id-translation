"""Types related to translation fetching."""

import typing as _t
from dataclasses import KW_ONLY as _KW_ONLY
from dataclasses import dataclass as _dataclass

from .. import types as _tt
from ..offline import types as _ot


@_dataclass(frozen=True)
class IdsToFetch(_t.Generic[_tt.SourceType, _tt.IdType]):
    """A source and the IDs to fetch from it."""

    source: _tt.SourceType
    """Where to fetch from."""
    ids: set[_tt.IdType]
    """Unique IDs to fetch translations for."""


@_dataclass(frozen=True)
class FetchInstruction(_t.Generic[_tt.SourceType, _tt.IdType]):
    """Instructions passed from an ``AbstractFetcher`` to an implementation.

    :meth:`~id_translation.fetching.AbstractFetcher.fetch_translations` gets the placeholder names of the `source`, and
    a :class:`~id_translation.fetching.CacheAccess` gets the wanted names they were mapped from. Either way, every name
    in `placeholders` and `required` is one the source provides.
    """

    source: _tt.SourceType
    """Where to fetch from."""
    _: _KW_ONLY
    placeholders: _ot.PlaceholdersTuple
    """All desired placeholders in preferred order."""
    required: set[str]
    """Placeholders that must be included in the response."""
    placeholder_attributes: _ot.PlaceholderAttributes
    """See :attr:`Format.placeholder_attributes <id_translation.offline.Format.placeholder_attributes>` for details."""
    ids: set[_tt.IdType] | None
    """Unique IDs to fetch translations for."""
    task_id: int
    """Used for logging purposes."""
    enable_uuid_heuristics: bool
    """Improves matching when :py:class:`~uuid.UUID`-like IDs are in use.

    Implementations which have no UUID heuristics may silently ignore this flag.
    """

    @property
    def fetch_all(self) -> bool:
        """If ``True``, retrieve all available data."""
        return self.ids is None


@_dataclass(frozen=True)
class PartialCacheHit(_t.Generic[_tt.SourceType, _tt.IdType]):
    """Partial result of :meth:`CacheAccess.load <id_translation.fetching.CacheAccess.load>`: cached rows plus the IDs the cache vouches for.

    .. attention::

       Not supported for :attr:`FetchInstruction.fetch_all <id_translation.fetching.types.FetchInstruction.fetch_all>`
       instructions.

    Tells the :class:`~id_translation.fetching.AbstractFetcher` to fetch only the *missing* IDs and merge them with
    `translations`; see :meth:`CacheAccess.load <id_translation.fetching.CacheAccess.load>`. The fetcher may return more
    than the missing IDs; a fetched row then wins over a cached row for the same ID.
    """

    translations: _ot.PlaceholderTranslations[_tt.SourceType]
    """Cached :class:`~id_translation.offline.types.PlaceholderTranslations` for the requested IDs.

    May have no rows, to set the layout only; see :attr:`~id_translation.fetching.types.PartialCacheHit.placeholders`.
    """

    covered: set[_tt.IdType] | None = None
    """Requested IDs the cache vouches for.

    Default is the IDs in :attr:`~id_translation.fetching.types.PartialCacheHit.translations`; set it to also vouch for
    IDs that have no row, e.g. known-missing IDs for negative caching.
    """

    @property
    def placeholders(self) -> _ot.PlaceholdersTuple:
        """The placeholder ``tuple`` to fetch the missing IDs with, i.e. ``translations.placeholders``.

        The fetcher uses at least these placeholders, so a cache keeps its stored layout by returning it here, even
        when `translations` has no rows.
        """
        return self.translations.placeholders


FetchOperation = _t.Literal["FETCH", "FETCH_ALL"]
"""Key operation types for fetching."""
Operation = _t.Literal["INITIALIZE_SOURCES"] | FetchOperation
"""Key operation types for fetchers."""
