from collections.abc import Sequence
from typing import Any
from uuid import UUID


def try_cast_many(ids: Sequence[Any]) -> Sequence[Any]:
    if len(ids) == 0:
        return ids

    try:
        return list(map(UUID, ids))
    except (ValueError, AttributeError, TypeError):
        return ids


def try_cast_one(idx: Any) -> Any:
    if isinstance(idx, UUID):
        return idx

    try:
        return UUID(idx)
    except (ValueError, AttributeError, TypeError):
        return idx
