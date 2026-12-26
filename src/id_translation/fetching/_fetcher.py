from abc import abstractmethod
from collections.abc import Iterable, Sequence
from typing import Generic

from ..offline.types import PlaceholderAttributes, SourcePlaceholderTranslations
from ..transform.types import Transformer
from ..types import HasSources, IdType, SourceType
from .types import IdsToFetch


class Fetcher(Generic[SourceType, IdType], HasSources[SourceType]):
    """Interface for fetching translations from an external source."""

    @abstractmethod
    def initialize_sources(self, task_id: int | None = None) -> None:
        """Perform source discovery.

        Args:
            task_id: Used for logging.

        Notes:
            🧵 Thread safe in :class:`~id_translation.fetching.AbstractFetcher` and
            :class:`~id_translation.fetching.MultiFetcher`. See :ref:`thread-safety-fetchers` for details.

            Called implicitly, possibly repeatedly and from several threads, e.g. after a failed discovery or by each
            ``Translator`` sharing the fetcher. Bundled fetchers cache a successful result.

        See Also:
            🔑 This is a key event method. See :ref:`key-events` for details.
        """

    @property
    @abstractmethod
    def allow_fetch_all(self) -> bool:
        """``True`` if :meth:`~id_translation.fetching.Fetcher.fetch_all` is permitted."""

    def close(self) -> None:
        """Close the ``Fetcher``. Does nothing by default."""

    def get_transformer(
        self,
        source: SourceType,  # noqa: ARG002
    ) -> Transformer[IdType] | Sequence[Transformer[IdType]] | None:
        """Transformer(s) provided by this ``Fetcher`` for `source`.

        Provided transformers run first, ahead of any declared for the same source; see
        :ref:`Chaining transformers`.

        Args:
            source: A source served by this fetcher.

        Returns:
            A :class:`~id_translation.transform.types.Transformer`, a sequence thereof, or ``None`` (the default).

        Notes:
            Called by :meth:`Translator.initialize_sources() <id_translation.Translator.initialize_sources>`.
        """
        return None

    def _configured_transformers(self, source: SourceType) -> Sequence[Transformer[IdType]]:  # noqa: ARG002
        """Transformers configured for `source` in this fetcher's ``[fetching.transform]``-section, if any."""
        return ()

    @property
    def optional(self) -> bool:
        """Return ``True`` if this fetcher is `optional`.

        A :class:`~id_translation.fetching.MultiFetcher` may discard an optional child whose source discovery raises;
        see :meth:`MultiFetcher.initialize_sources <id_translation.fetching.MultiFetcher.initialize_sources>` for the
        errors it raises anyway. `optional` covers an unavailable source, not a misconfigured or broken one. Default is
        ``False``.
        """
        return False

    @abstractmethod
    def fetch(
        self,
        ids_to_fetch: Iterable[IdsToFetch[SourceType, IdType]],
        placeholders: Iterable[str] = (),
        *,
        required: Iterable[str] = (),
        placeholder_attributes: PlaceholderAttributes | None = None,
        task_id: int | None = None,
        enable_uuid_heuristics: bool = False,
    ) -> SourcePlaceholderTranslations[SourceType]:
        """Retrieve placeholder translations from the source.

        Args:
            ids_to_fetch: :class:`~id_translation.fetching.types.IdsToFetch` instances, at most one per source, as the
                :class:`~id_translation.Translator` passes them; other callers merge the IDs of a source themselves.
                :class:`~id_translation.fetching.AbstractFetcher` raises ``ValueError`` for a repeat.
            placeholders: All desired placeholders in preferred order.
            required: Placeholders that must be included in the response.
            placeholder_attributes: Attributes accessed for each placeholder.
            task_id: Used for logging.
            enable_uuid_heuristics: Improves matching when :py:class:`~uuid.UUID`-like IDs are in use.

        Returns:
            A dict ``{source: PlaceholderTranslations}``.

        Raises:
            ~id_translation.fetching.exceptions.UnknownPlaceholderError: If a placeholder is unknown to the ``Fetcher``.
            ~id_translation.fetching.exceptions.UnknownSourceError: If a source is unknown to the ``Fetcher``.
            ~id_translation.fetching.exceptions.ForbiddenOperationError: If fetching all IDs is not possible or
                permitted.
            ~id_translation.fetching.exceptions.ImplementationError: For an error in the implementation.

        Notes:
            Placeholders, typically database columns, are the components of a translation; see
            :class:`~id_translation.offline.Format`.

        See Also:
            🔑 This is a key event method. See :ref:`key-events` for details.
        """

    @abstractmethod
    def fetch_all(
        self,
        placeholders: Iterable[str] = (),
        *,
        required: Iterable[str] = (),
        placeholder_attributes: PlaceholderAttributes | None = None,
        sources: set[SourceType] | None = None,
        task_id: int | None = None,
        enable_uuid_heuristics: bool = False,
    ) -> SourcePlaceholderTranslations[SourceType]:
        """Fetch as much data as possible.

        Args:
            placeholders: All desired placeholders in preferred order.
            required: Placeholders that must be included in the response.
            placeholder_attributes: Attributes accessed for each placeholder.
            sources: Sources to fetch; all if ``None``.
            task_id: Used for logging.
            enable_uuid_heuristics: Improves matching when :py:class:`~uuid.UUID`-like IDs are in use.

        Returns:
            A dict ``{source: PlaceholderTranslations}``.

        Raises:
            ~id_translation.fetching.exceptions.ForbiddenOperationError: If fetching all IDs is not possible or
                permitted.
            ~id_translation.fetching.exceptions.UnknownPlaceholderError: If a placeholder is unknown to the ``Fetcher``.
            ~id_translation.fetching.exceptions.UnknownSourceError: If `sources` holds a source the ``Fetcher`` does not
                serve.
            ~id_translation.fetching.exceptions.ImplementationError: For an error in the implementation.

        See Also:
            🔑 This is a key event method. See :ref:`key-events` for details.
        """
