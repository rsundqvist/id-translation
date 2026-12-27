"""Translation of IDs with flexible formatting and name matching.

For an introduction to translation, see :ref:`translation-primer` and :ref:`mapping-primer`.

Environment variables
---------------------
.. envvar:: ID_TRANSLATION_DISABLED

   Global switch. When ``true``, the :meth:`Translator.translate <id_translation.Translator.translate>`-method returns
   immediately. This means that:

   * IDs are not converted to :py:class:`str`.
   * With ``copy=True``, the input itself is returned, not a copy.

   To keep returning strings, use :envvar:`ID_TRANSLATION_SKIP_FETCH` instead.

.. envvar:: ID_TRANSLATION_SKIP_FETCH

   When ``true``, an online :meth:`~id_translation.Translator.translate` call still discovers sources and maps names,
   but treats mapped IDs as unknown without fetching translations or applying transformers. The call emits
   :class:`~id_translation.exceptions.TranslationDisabledWarning` and skips verification against `max_fails`.

   IDs are formatted with `default_fmt` and `default_fmt_placeholders`. IO options for unknown IDs still apply.
   For example, ``pandas`` with ``missing_as_nan=True`` returns missing values and ``polars`` with ``fast=True`` returns
   empty strings.

   Offline translation, ``fetch()``, ``go_offline()`` and ``map()`` are unaffected. :envvar:`ID_TRANSLATION_DISABLED`
   takes precedence.

.. envvar:: ID_TRANSLATION_SUPPRESS_IO_KWARGS_ERRORS

   Global switch. Set to ``true`` (not recommended) to ignore bad `io_kwargs` (e.g. an unknown keyword argument for
   the resolved :class:`~id_translation.dio.DataStructureIO` implementation) instead of raising. The implementation
   is constructed without `io_kwargs` instead, and the error is logged as a warning.

.. envvar:: ID_TRANSLATION_SUPPRESS_OPTIONAL_FETCHER_INIT_ERRORS

   Global switch. Set to ``true`` (not recommended) to allow the :meth:`~id_translation.toml.TranslatorFactory` to
   discard `optional` fetchers that raise when imported or initialized. See the :ref:`documentation <optional-fetchers>`
   for details.

.. envvar:: ID_TRANSLATION_VERBOSE

   Global switch. Set to ``true`` to overwrite the default :data:`~id_translation.logging.ENABLE_VERBOSE_LOGGING` value.
   Note that this variable is only read once (on module import). See the :ref:`documentation <translation-logging>` for
   details.
"""

from ._translator import Translator

__all__ = [
    "Translator",
    "__version__",  # Make MyPy happy
]

__version__ = "1.5.0.dev1"
