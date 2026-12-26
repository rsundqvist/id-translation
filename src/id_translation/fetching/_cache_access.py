from abc import ABC, abstractmethod
from typing import Generic

from id_translation._utils import add_hints, type_name
from id_translation.fetching.types import FetchInstruction, PartialCacheHit
from id_translation.offline.types import PlaceholderTranslations
from id_translation.types import IdType, SourceType

from ._fetcher import Fetcher


class CacheAccess(ABC, Generic[SourceType, IdType]):
    """Interface for user-managed caching.

    Implement the abstract methods and pass the instance to the fetcher. Concurrent translations may call these
    methods from several threads at once. See the :ref:`🚀 examples page <caching_example>`.
    """

    _parent: "Fetcher[SourceType, IdType] | None" = None  # Class-level, so a subclass need not call `__init__`.

    def __init__(self) -> None:
        self._parent = None

    @property
    def enabled(self) -> bool:
        """``True`` (the default) enables this ``CacheAccess``; if ``False``, nothing is loaded or stored."""
        return True

    @abstractmethod
    def load(
        self,
        instr: FetchInstruction[SourceType, IdType],
    ) -> PlaceholderTranslations[SourceType] | PartialCacheHit[SourceType, IdType] | None:
        """Load cached translations.

        Return one of:

        * A :class:`~id_translation.offline.types.PlaceholderTranslations` covering every requested ID: a complete hit,
          used as is. :meth:`~id_translation.fetching.CacheAccess.store` is not called.
        * ``None``: a miss. :meth:`~id_translation.fetching.AbstractFetcher.fetch_translations` runs for all IDs, then
          :meth:`~id_translation.fetching.CacheAccess.store`.
        * A :class:`~id_translation.fetching.types.PartialCacheHit`: only the *missing* IDs are fetched and merged with
          the cached rows; :meth:`~id_translation.fetching.CacheAccess.store` receives the fetched rows only. Not
          supported for :attr:`~id_translation.fetching.types.FetchInstruction.fetch_all` instructions.

        Args:
            instr: A :class:`~id_translation.fetching.types.FetchInstruction` in wanted names, like the `translations`
                passed to :meth:`~id_translation.fetching.CacheAccess.store`. Return translations in the same names.

        Returns:
            One of the above. Anything else, including translations for another source than that of `instr`, raises an
            :class:`~id_translation.fetching.exceptions.ImplementationError`.
        """

    @abstractmethod
    def store(
        self,
        instr: FetchInstruction[SourceType, IdType],
        translations: PlaceholderTranslations[SourceType],
    ) -> None:
        """Store fetched translations.

        Called after :meth:`~id_translation.fetching.CacheAccess.load` returns ``None``, and after a
        :class:`~id_translation.fetching.types.PartialCacheHit` with an instruction for the IDs the hit did not cover;
        never with translations that :meth:`~id_translation.fetching.CacheAccess.load` returned. Storing is optional,
        e.g. only when :attr:`FetchInstruction.fetch_all <id_translation.fetching.types.FetchInstruction.fetch_all>` is
        ``True``.

        Args:
            instr: The :class:`~id_translation.fetching.types.FetchInstruction` that produced the `translations`, in
                wanted names.
            translations: Fetched :class:`~id_translation.offline.types.PlaceholderTranslations` in wanted names,
                always including ``id`` (``translations.placeholders.index("id")``).
        """

    @property
    def parent(self) -> Fetcher[SourceType, IdType]:
        """The owning :class:`~id_translation.fetching.Fetcher`.

        Set by the owner with :meth:`~id_translation.fetching.CacheAccess.set_parent`; an
        :class:`~id_translation.fetching.AbstractFetcher` does so when constructed.

        Raises:
            RuntimeError: If no parent is set yet.
        """
        if self._parent is None:
            exc = RuntimeError(f"{type_name(self, include_module=False)} has no parent fetcher yet.")
            add_hints(exc, "The fetcher it is passed to sets the parent when it is constructed.")
            raise exc
        return self._parent

    def set_parent(self, parent: Fetcher[SourceType, IdType]) -> None:
        """Set parent instance.

        Args:
            parent: A :class:`~id_translation.fetching.Fetcher`.

        Raises:
            RuntimeError: If another parent is already set.
        """
        if self._parent is not None and self._parent is not parent:
            name = type_name(self, include_module=False)
            exc = RuntimeError(f"{name} already belongs to {self._parent}; a CacheAccess serves one fetcher.")
            add_hints(exc, "Give each fetcher its own CacheAccess instance.")
            raise exc
        self._parent = parent
