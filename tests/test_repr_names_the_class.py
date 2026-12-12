from typing import Any

import pytest

from id_translation.fetching import PandasFetcher
from id_translation.mapping import DirectionalMapping, HeuristicScore, Mapper
from id_translation.offline import Format, TranslationMap


class _Func:
    def func(self) -> None:  # ``tname()`` follows a ``func`` attribute, even on a type.
        pass


class FuncFormat(_Func, Format):
    pass


class FuncTranslationMap(_Func, TranslationMap[str, str, int]):
    pass


class FuncDirectionalMapping(_Func, DirectionalMapping[str, str]):
    pass


class FuncMapper(_Func, Mapper[str, str, None]):
    pass


class FuncHeuristicScore(_Func, HeuristicScore[str, str, None]):
    pass


class FuncPandasFetcher(_Func, PandasFetcher[int]):
    pass


@pytest.mark.parametrize(
    "obj",
    [
        FuncFormat("{id}"),
        FuncTranslationMap({}),
        FuncDirectionalMapping(left_to_right={"a": ("b",)}),
        FuncMapper(),
        FuncHeuristicScore("equality", ["force_lower_case"]),
        FuncPandasFetcher(read_function="read_csv"),
    ],
    ids=lambda obj: type(obj).__name__,
)
def test_repr(obj: Any) -> None:
    assert repr(obj).startswith(f"{type(obj).__name__}(")


def test_heuristic_score_str() -> None:
    assert str(FuncHeuristicScore("equality", ["force_lower_case"])).startswith("FuncHeuristicScore(")
