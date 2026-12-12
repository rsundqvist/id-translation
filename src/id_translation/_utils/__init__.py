import secrets as _secrets
import shutil as _shutil
from collections.abc import Callable as _Callable
from collections.abc import Iterable as _Iterable
from collections.abc import Mapping as _Mapping
from pathlib import Path as _Path
from typing import IO as _IO
from typing import Any as _Any

from rics.misc import tname as _tname

DOC_LINK: str

__all__ = [
    "DOC_LINK",
    "add_hints",
    "as_tuple",
    "json_keys",
    "replace_atomically",
    "require_bool",
    "type_name",
]


def add_hints(exc: BaseException, hints: str | _Iterable[str]) -> None:
    """Attach `hints` to `exc` as PEP 678 notes, each prefixed with ``Hint: ``."""
    for hint in (hints,) if isinstance(hints, str) else hints:
        exc.add_note(f"Hint: {hint}")


def replace_atomically(path: _Path, write: _Callable[[_IO[bytes]], _Any]) -> None:
    """Call `write` on a temporary file next to `path`, then move it into place; readers see the old file or the new.

    As when writing to `path` in place, a symbolic link's target is replaced, and a replaced file keeps its mode.
    """
    if path.is_symlink():
        path = path.resolve()
    tmp = path.with_name(f".{path.name}.{_secrets.token_hex(8)}.tmp")
    f = tmp.open("xb")  # Not mkstemp(), whose files are private (0600): the umask applies, as for open(path, "wb").
    try:
        with f:
            write(f)
        if path.exists():
            _shutil.copymode(path, tmp)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def require_bool(**flags: _Any) -> None:
    """Raise for a flag that is not a ``bool``: a TOML string such as ``'false'`` is truthy."""
    for name, value in flags.items():
        if not isinstance(value, bool):
            raise TypeError(f"Bad {name} of type {type_name(value)}; expected a bool.")


def as_tuple(values: _Iterable[_Any] | str) -> tuple[_Any, ...]:
    """Convert `values` to a tuple, treating a bare string as a single value rather than a sequence of characters."""
    return (values,) if isinstance(values, str) else tuple(values)


def json_keys(mapping: _Mapping[_Any, _Any]) -> dict[_Any, _Any]:
    """Make `mapping` usable as a log extra: ``json.dumps`` rejects a key such as a tuple name or source.

    A formatter's ``default=`` hook does not apply to keys. Other keys are kept as they are.
    """
    return {_to_json_key(k): v for k, v in mapping.items()}


def _to_json_key(key: _Any) -> str | int | float | None:
    if key is None or isinstance(key, (str, int, float)):
        return key

    # A user's __str__ may raise, and logging must not make translation fail.
    try:
        return str(key)
    except Exception:
        return object.__repr__(key)


def type_name(obj: _Any, *, include_module: bool = True) -> str:
    """Name the type of `obj`, e.g. ``'polars.DataFrame'``, without inspecting `obj` or following a ``func`` of its type."""
    return _tname(type(obj), attrs=None, include_module=include_module)


def __getattr__(name: str) -> _Any:
    if name == "DOC_LINK":
        from id_translation import __version__  # noqa: PLC0415

        def _is_release(v: str) -> bool:
            parts = v.split(".")
            return len(parts) == 3 and all(map(str.isdigit, parts))  # noqa: PLR2004

        version = f"v{__version__}" if _is_release(__version__) else "latest"

        return f"https://id-translation.readthedocs.io/en/{version}/"

    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
