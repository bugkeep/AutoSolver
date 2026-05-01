"""
验证器测试——覆盖各种非法输入。
"""

from __future__ import annotations

from autosolver.models import Instance, Order, PairScore, Rider, Solution
from autosolver.validator import validate


def _make_instance(orders=None, riders=None, pair_scores=None,
                   max_riders=1, max_orders=1) -> Instance:
    return Instance(
        orders={o.id: o for o in (orders or [])},
        riders={r.id: r for r in (riders or [])},
        pair_scores={(p.order_id, p.rider_id): p for p in (pair_scores or [])},
        max_riders_per_order=max_riders,
        max_orders_per_rider=max_orders,
    )


def test_empty_solution_is_valid() -> None:
    instance = _make_instance(
        orders=[Order("o1")],
        riders=[Rider("r1")],
        pair_scores=[PairScore("o1", "r1", 1.0)],
    )
    errors = validate(instance, Solution(assignments={}))
    assert errors == []


def test_unknown_order() -> None:
    instance = _make_instance()
    errors = validate(instance, Solution(assignments={"o_unknown": ["r1"]}))
    assert any("Unknown order" in e for e in errors)


def test_unknown_rider() -> None:
    instance = _make_instance(orders=[Order("o1")])
    errors = validate(instance, Solution(assignments={"o1": ["r_unknown"]}))
    assert any("Unknown rider" in e for e in errors)


def test_exceeds_max_riders_per_order() -> None:
    instance = _make_instance(
        orders=[Order("o1")],
        riders=[Rider("r1"), Rider("r2")],
        pair_scores=[PairScore("o1", "r1", 1.0), PairScore("o1", "r2", 2.0)],
        max_riders=1,
    )
    errors = validate(instance, Solution(assignments={"o1": ["r1", "r2"]}))
    assert any("limit is 1" in e for e in errors)


def test_exceeds_max_orders_per_rider() -> None:
    instance = _make_instance(
        orders=[Order("o1"), Order("o2")],
        riders=[Rider("r1")],
        pair_scores=[PairScore("o1", "r1", 1.0), PairScore("o2", "r1", 2.0)],
        max_orders=1,
    )
    errors = validate(instance, Solution(assignments={"o1": ["r1"], "o2": ["r1"]}))
    assert any("has 2 orders" in e for e in errors)


def test_duplicate_rider() -> None:
    instance = _make_instance(
        orders=[Order("o1")],
        riders=[Rider("r1")],
        pair_scores=[PairScore("o1", "r1", 1.0)],
        max_riders=2,
    )
    errors = validate(instance, Solution(assignments={"o1": ["r1", "r1"]}))
    assert any("duplicate" in e for e in errors)


def test_missing_pair_score() -> None:
    instance = _make_instance(
        orders=[Order("o1")],
        riders=[Rider("r1")],
        pair_scores=[],
    )
    errors = validate(instance, Solution(assignments={"o1": ["r1"]}))
    assert any("Missing pair score" in e for e in errors)


def test_valid_solution() -> None:
    instance = _make_instance(
        orders=[Order("o1"), Order("o2")],
        riders=[Rider("r1"), Rider("r2")],
        pair_scores=[PairScore("o1", "r1", 1.0), PairScore("o2", "r2", 2.0)],
    )
    errors = validate(instance, Solution(assignments={"o1": ["r1"], "o2": ["r2"]}))
    assert errors == []
