"""Errors raised by the TOML configuration layer, i.e. :meth:`Translator.from_config <id_translation.Translator.from_config>`."""

from collections.abc import Iterable as _Iterable

from .._utils import add_hints as _add_hints


class ConfigFileError(Exception):
    """A configuration file failed id-translation's own checks.

    Raised by :meth:`Translator.from_config <id_translation.Translator.from_config>` and the functions it uses, with a
    hint naming the file: an unknown key, a misplaced section, a section key that names a class that cannot be
    imported, a file that is not UTF-8 or not valid TOML or has malformed interpolation syntax, or a failed
    ``metaconf.toml`` check. The original error, if any, is the cause. It is also raised when every fetcher was
    discarded as optional; the logged errors say why.

    Errors from code the file names, or from the environment, propagate as themselves, usually with the same hint:
    whatever a fetcher, transformer, mapper or the :class:`~id_translation.Translator` raises when created (an
    :class:`ImportError` for a missing driver, an :class:`OSError` for a refused connection, a :class:`TypeError` for a
    bad ``[translator]`` argument), and an unset environment variable
    (:class:`rics.env.interpolation.UnsetVariableError`). A file that cannot be read raises an :class:`OSError` as is.

    A :attr:`~id_translation.toml.TranslatorFactory.FETCHER_FACTORY` or
    :attr:`~id_translation.toml.TranslatorFactory.TRANSFORMER_FACTORY` implementation may raise one for a section that
    breaks its own rules.

    Args:
        msg: The error message.
        hints: Additional context, attached as notes.
    """

    def __init__(self, msg: str, *, hints: str | _Iterable[str] = ()) -> None:
        super().__init__(msg)
        _add_hints(self, hints)
