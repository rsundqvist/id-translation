import logging
from collections.abc import Iterable
from typing import Any

import pytest
from rics.collections.dicts import InheritedKeysDict

from id_translation.mapping import Cardinality, HeuristicScore, Mapper, exceptions
from id_translation.mapping.exceptions import MappingError, ScoringDisabledError, UserMappingError, UserMappingWarning
from id_translation.mapping.types import MatchTuple


def _weird_score(value: str, candidates: Iterable[int], _context: None) -> Iterable[float]:
    """Reads each digit of an int candidate as a letter (1 -> 'a', 2 -> 'b'): 'a' scores 1.0 against 1 and 0.5 against 12."""
    assert len(value) == 1

    mapping = {"1": "a", "2": "b"}

    for string_cand in map(str, map(str, candidates)):
        ab_cand = [mapping[sc] for sc in string_cand]
        yield float(value in ab_cand) / len(ab_cand)


@pytest.fixture(scope="module")
def candidates() -> MatchTuple[str]:
    return "a", "ab", "b"


def test_equality(candidates):
    mapper: Mapper[str, str, None] = Mapper("equality")
    assert mapper.apply(candidates, ["a"]).flatten() == {"a": "a"}
    assert mapper.apply(candidates, ["b"]).flatten() == {"b": "b"}
    assert mapper.apply(candidates, ["a", "b"]).flatten() == {"a": "a", "b": "b"}


def test_with_overrides(candidates):
    mapper: Mapper[str, str, None] = Mapper(overrides={"a": "fixed"})
    assert mapper.apply(["a"], candidates).left_to_right == {"a": ("fixed",)}
    assert mapper.apply(["b"], candidates).left_to_right == {"b": ("b",)}
    assert mapper.apply(["a", "b"], candidates).left_to_right == {"a": ("fixed",), "b": ("b",)}


@pytest.mark.parametrize(
    "user_override, expected",
    [
        ("ab", ("ab",)),
        (None, ("fixed",)),
    ],
)
def test_user_override(candidates, user_override, expected):
    mapper: Mapper[str, str, None] = Mapper(overrides={"a": "fixed"})
    actual = mapper.apply(["a"], candidates, override_function=lambda *args: user_override).left_to_right
    assert actual == {"a": expected}


def test_user_overrides_ignore_unknown(candidates):
    mapper: Mapper[str, str, None] = Mapper(overrides={"a": "fixed"}, on_unknown_user_override="warn")
    with pytest.warns(UserMappingWarning):
        assert mapper.apply(["a"], candidates, override_function=lambda *args: "bad").left_to_right == {"a": ("fixed",)}

    mapper = Mapper(overrides={"a": "fixed"}, on_unknown_user_override="raise")
    with pytest.raises(UserMappingError):
        mapper.apply(["a"], candidates, override_function=lambda *args: "bad")


@pytest.mark.parametrize(
    "values, expected, allow_multiple",
    [
        ("a", {"a": (1, 12)}, True),
        ("b", {"b": (2, 12)}, True),
        ("ab", {"a": (1, 12), "b": (2, 12)}, True),
        ("a", {"a": (1,)}, False),
        ("b", {"b": (2,)}, False),
        ("ab", {"a": (1,), "b": (2,)}, False),
    ],
)
def test_multiple_matches(values, expected, allow_multiple):
    mapper: Mapper[str, int, None] = Mapper(
        min_score=0.1,
        score_function=_weird_score,
        cardinality=None if allow_multiple else Cardinality.OneToOne,
    )
    assert mapper.apply(values, {1, 2, 12}).left_to_right == expected


@pytest.mark.parametrize(
    "values, expected, allow_multiple",
    [
        ("a", {"a": (-1,)}, True),
        ("b", {"b": (2, 12)}, True),
        ("ab", {"a": (-1,), "b": (2, 12)}, True),
        ("a", {"a": (-1,)}, False),
        ("b", {"b": (2,)}, False),
        ("ab", {"a": (-1,), "b": (2,)}, False),
    ],
)
def test_multiple_matches_with_overrides(values, expected, allow_multiple):
    mapper: Mapper[str, int, None] = Mapper(
        overrides={"a": -1},
        min_score=0.1,
        score_function=_weird_score,
        cardinality=None if allow_multiple else Cardinality.OneToOne,
    )
    assert mapper.apply(values, {1, 2, 12}).left_to_right == expected


@pytest.mark.parametrize("context_sensitive", [False, True])
def test_blocking_override(context_sensitive):
    overrides: Any = {"a": "_"}
    if context_sensitive:
        overrides = InheritedKeysDict(specific={"ctx": overrides})
    mapper: Mapper[str, str, str] = Mapper("equality", overrides=overrides, on_unmapped="raise")

    dm = mapper.apply(["a", "b"], ["a", "b"], "ctx")
    assert dm.left_to_right == {"b": ("b",)}
    assert "_" not in dm.right


def test_mapping_failure(candidates):
    mapper: Mapper[int, str, None] = Mapper(on_unmapped="raise")
    with pytest.raises(exceptions.MappingError):
        mapper.apply((3, 4), candidates)


@pytest.mark.parametrize("filtered", [{"y"}, {"x", "y"}])
def test_unmapped_after_filter(filtered: set[str]) -> None:
    # A value is unmapped when it keeps at least one candidate after filtering. Once every candidate is filtered out,
    # the filter decided the value should not map, so it is not reported.

    def remove_filtered(_value: str, candidates: Iterable[str], _context: None) -> set[str]:
        return set(candidates) - filtered

    mapper: Mapper[str, str, None] = Mapper(
        "equality",
        on_unmapped="raise",
        filter_functions=[(remove_filtered, {})],
    )

    if filtered == {"x", "y"}:
        assert mapper.apply(["a"], ["x", "y"]).left_to_right == {}
    else:
        with pytest.raises(exceptions.UnmappedValuesError, match=r"Could not map \['a'\]"):
            mapper.apply(["a"], ["x", "y"])


def test_caller_kwargs_are_not_mutated() -> None:
    score_kwargs: dict[str, Any] = {"positional_penalty": 0.0}
    filter_kwargs: dict[str, Any] = {"regex": ".*"}
    mapper: Mapper[str, str, None] = Mapper(
        HeuristicScore[str, str, None]("modified_hamming", heuristics=[]),
        score_function_kwargs=score_kwargs,
        filter_functions=[("filter_names", filter_kwargs)],
    )
    before = mapper.copy()

    mapper.apply(["a"], ["aa", "b"], task_id=7)

    assert score_kwargs == {"positional_penalty": 0.0}
    assert filter_kwargs == {"regex": ".*"}
    assert mapper == before, "per-call task_id stored on the mapper"


def test_bad_filter(candidates):
    mapper: Mapper[int, str, None] = Mapper(filter_functions=[(lambda *_: {3, 4}, {})])
    with pytest.raises(exceptions.BadFilterError):
        mapper.apply((3, 4), candidates)


@pytest.mark.parametrize(("function", "context"), [("filter_names", "source"), ("filter_sources", None)])
def test_misused_filter_names_itself(function, context):
    mapper: Mapper[str, str, str | None] = Mapper(filter_functions=[(function, {"regex": ".*"})])
    with pytest.raises(exceptions.BadFilterError, match=rf"filter_functions\.{function}'"):
        mapper.apply(["id"], ["id"], context)


def test_score_function_receives_candidates_in_caller_order():
    received: list[list[int]] = []

    def score_function(_value: str, candidates: Iterable[int], _context: None) -> Iterable[float]:
        received.append(list(candidates))
        return [1.0] * len(received[-1])

    # Small ints hash to themselves; an unordered set of these candidates would iterate as [0, 1, 2, 3].
    candidates = [3, 1, 2, 0]

    Mapper(score_function).compute_scores(["v"], candidates)
    assert received == [[3, 1, 2, 0]]

    received.clear()
    mapper: Mapper[str, int, None] = Mapper(
        score_function,
        filter_functions=[(lambda _value, candidates, _context: set(candidates) - {2}, {})],
    )
    mapper.compute_scores(["v"], candidates)
    assert received == [[3, 1, 0]]


def test_tied_scores_prefer_earlier_candidates():
    mapper: Mapper[str, str, None] = Mapper(score_function="modified_hamming", min_score=0.1)
    assert mapper.apply(["aa"], ["ba", "ca"]).flatten() == {"aa": "ba"}
    assert mapper.apply(["aa"], ["ca", "ba"]).flatten() == {"aa": "ca"}


@pytest.mark.parametrize(
    "values, expected",
    [
        ([1] + [2] * 999, {1: 0}),
        ([2] + [1] * 999, {2: 0}),
    ],
)
def test_conflicting_overrides_prioritizes_first(values, expected):
    mapper: Mapper[int, int, None] = Mapper(
        score_function=lambda *_: [1] * len(values), cardinality="1:1", overrides={v: 0 for v in values}
    )
    assert mapper.apply(values, reversed(values)).flatten() == expected


@pytest.mark.parametrize(
    "values, expected",
    [
        ([1] + [2] * 999, {1: 0}),
        ([2] + [1] * 999, {2: 0}),
    ],
)
def test_conflicting_function_overrides_prioritizes_first(values, expected):
    mapper: Mapper[int, int, None] = Mapper(score_function=lambda *_: [1] * len(values), cardinality="1:1")
    assert mapper.apply(values, [0, *reversed(values)], override_function=lambda *_: 0).flatten() == expected


def test_context_sensitive_overrides():
    mapper = Mapper(
        overrides=InheritedKeysDict(
            default={"value0": "default0", "value1": "default1"},
            specific={
                0: {"value0": "c0-override-0"},
                1: {"value0": "c1-override-0"},
            },
        )
    )
    values = ["value0", "value1"]
    assert mapper.apply(values, [""], 0).flatten() == {"value0": "c0-override-0", "value1": "default1"}
    assert mapper.apply(values, [""], 1).flatten() == {"value0": "c1-override-0", "value1": "default1"}
    assert mapper.apply(values, [""], 1999).flatten() == {"value0": "default0", "value1": "default1"}

    with pytest.raises(MappingError, match="Must pass a context"):
        mapper.apply(values, [""])


def test_copy():
    assert Mapper() == Mapper()
    assert Mapper() == Mapper().copy()


def test_copy_keeps_the_logger():
    mapper: Mapper[str, str, None] = Mapper()
    mapper.logger = logging.getLogger("custom")

    assert mapper.copy(on_unmapped="warn").logger is mapper.logger


def test_disabled():
    mapper: Mapper[str, int, None]

    mapper = Mapper("disabled", overrides={"a": 1}, score_function_kwargs=dict(strict=True))

    assert mapper.apply("a", {1}).flatten() == {"a": 1}
    with pytest.raises(ScoringDisabledError) as e:
        mapper.compute_scores("ab", {1})
    assert e.value.value == "b"

    mapper = Mapper("disabled", overrides={"a": 1}, score_function_kwargs=dict(strict=False))
    assert mapper.apply("ab", {1}).flatten() == {"a": 1}
    assert mapper.apply("b", {1}).flatten() == {}


@pytest.mark.parametrize("seed", ["0", "1"])
def test_apply_keeps_the_order_of_the_values(seed, monkeypatch, tmp_path):
    from ..conftest import run_python

    monkeypatch.setenv("PYTHONHASHSEED", seed)  # A set's iteration order changes with it.
    values = ["customer", "film", "category", "staff", "store"]
    code = f"""from id_translation.mapping import DirectionalMapping, Mapper
print(list(Mapper().apply({values}, {values}, None).left))
print(list(DirectionalMapping(left_to_right={{v: ["x"] for v in {values}}}).right_to_left["x"]))
"""
    assert run_python("-c", code, cwd=tmp_path).splitlines() == [str(values)] * 2


@pytest.mark.parametrize("seed", ["0", "1"])
def test_errors_keep_the_order_of_the_values_and_candidates(seed, monkeypatch, tmp_path):
    from ..conftest import run_python

    monkeypatch.setenv("PYTHONHASHSEED", seed)  # A set's iteration order changes with it.
    values = ["customer", "film", "category", "staff", "store"]
    code = f"""from id_translation.mapping import Mapper
from id_translation.mapping.exceptions import UnmappedValuesError, UserMappingError
try:
    Mapper("modified_hamming", min_score=1e-4, cardinality="1:1", on_unmapped="raise").apply({values}, ["customers"])
except UnmappedValuesError as e:
    print(list(e.unmapped))
try:
    Mapper(on_unknown_user_override="raise").apply(["a"], {values}, override_function=lambda *_: "x")
except UserMappingError as e:
    print(list(e.candidates))
"""
    unmapped = [v for v in values if v != "category"]  # The best match for 'customers'.
    assert run_python("-c", code, cwd=tmp_path).splitlines() == [str(unmapped), str(values)]


def test_nan_score_raises():
    mapper: Mapper[str, str, None] = Mapper(lambda v, cs, ctx: [float("nan") for _ in cs])
    with pytest.raises(MappingError, match="returned NaN"):
        mapper.apply(["v"], ["c"])


def test_nan_alias_score_raises():
    """``max()`` drops a NaN alias score unless ``HeuristicScore`` keeps it."""

    def score(value: str, candidates: Iterable[str], _context: None) -> list[float]:
        return [float("nan") if value == "v_id" else 0.0 for _ in candidates]

    alias = ("value_fstring_alias", {"fstring": "{value}_id"})
    mapper: Mapper[str, str, None] = Mapper(HeuristicScore(score, heuristics=[alias]))
    with pytest.raises(MappingError, match="returned NaN"):
        mapper.apply(["v"], ["c"])
