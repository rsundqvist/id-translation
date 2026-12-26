"""Classes used for ID and translation transformation."""

import typing as _t
from collections import abc as _abc

from ..types import IdType as _IdType
from ..types import SourceType as _SourceType


@_t.runtime_checkable
class Transformer(_t.Protocol[_IdType]):
    r"""Transformation API type.

    .. warning::

       :meth:`~id_translation.transform.types.Transformer.update_ids` is **not** called when the
       :class:`~id_translation.Translator` is offline.

    Transformers live as long as their owner, the :class:`~id_translation.Translator`; see
    :meth:`Translator.register_transformer() <id_translation.Translator.register_transformer>` and the
    :ref:`transformation-primer`. :class:`~id_translation.transform.BitmaskTransformer` is a concrete example.
    Concurrent translations may call a transformer from several threads at once.

    .. important::

       Implementations should be **idempotent**; methods are not paired. One
       :meth:`~id_translation.transform.types.Transformer.update_ids` call may be followed by any number of
       :meth:`~id_translation.transform.types.Transformer.update_translations` calls, e.g. offline or with
       ``max_fails<1``.
    """

    def update_ids(self, ids: set[_IdType], /) -> None:
        """Adjust the IDs about to be fetched from one source, in place.

        Args:
            ids: IDs about to be fetched.
        """

    def update_translations(self, translations: dict[_IdType, str], /) -> None:
        """Update real translations.

        Called by the :class:`~id_translation.offline.MagicDict` during initialization.

        Args:
            translations: A dict ``{id: translation}`` of real translations.
        """

    def try_add_missing_key(
        self,
        key: _IdType,
        /,
        *,
        translations: _t.MutableMapping[_IdType, str],
    ) -> None:
        """Attempt to create and add a translation for an unknown ID.

        Called by :class:`~id_translation.offline.MagicDict` when an unknown ID is requested.

        Args:
            key: An ID missing from `translations`.
            translations: The translations; typically the calling :class:`~id_translation.offline.MagicDict`.
        """


Transformers = dict[_SourceType, Transformer[_IdType]]
"""A dict ``{source: transformer}`` of initialized :class:`~id_translation.transform.types.Transformer` instances.

The resolved form: exactly one transformer per source. Chains are a single
:class:`~id_translation.transform.TransformerStack`.
"""

TransformersArg = _abc.Mapping[_SourceType, Transformer[_IdType] | _abc.Sequence[Transformer[_IdType]]]
"""Argument form of :data:`~id_translation.transform.types.Transformers`, accepting a chain per source.

A sequence is normalized into a :class:`~id_translation.transform.TransformerStack`, in the given order. See
:meth:`Translator.register_transformer() <id_translation.Translator.register_transformer>`.
"""

OnExistingTransformer = _t.Literal["raise", "append", "overwrite"]
"""Action to take when a source already has a :class:`~id_translation.transform.types.Transformer`.

The `on_existing` argument of :meth:`Translator.register_transformer()
<id_translation.Translator.register_transformer>`.
"""
