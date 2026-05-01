"""
评估器测试。
"""

from __future__ import annotations

import pytest

from autosolver.evaluator import evaluate
from autosolver.models import (
    EvaluationResult,
    Instance,
    Order,
    PairScore,
    Rider,
    Solution,
    is_better,
)


def _make_instance() -> Instance:
    return Instance(
        orders={"o1": Order("o1"), "o2": Order("o2")},
        riders={"r1": Rider("r1"), "r2": Rider("r2")},
        pair_scores={
            ("o1", "r1"): PairScore("o1", "r1", 2.0),
            ("o1", "r2"): PairScore("o1", "r2", 5.0),
            ("o2", "r1"): PairScore("o2", "r1", 3.0),
            ("o2", "r2"): PairScore("o2", "r2", 1.0),
        },
    )


def test_evaluate_simple() -> None:
    instance = _make_instance()
    solution = Solution(assignments={"o1": ["r1"], "o2": ["r2"]})
    result = evaluate(instance, solution)
    assert result.accepted_count == 2
    assert result.total_score == 3.0


def test_evaluate_empty() -> None:
    instance = _make_instance()
    result = evaluate(instance, Solution())
    assert result.accepted_count == 0
    assert result.total_score == 0.0


def test_evaluate_partial() -> None:
    instance = _make_instance()
    solution = Solution(assignments={"o1": ["r1"]})
    result = evaluate(instance, solution)
    assert result.accepted_count == 1
    assert result.total_score == 2.0


def test_is_better_higher_count_wins() -> None:
    a = EvaluationResult(3, 100.0)
    b = EvaluationResult(2, 10.0)
    assert is_better(a, b)
    assert not is_better(b, a)


def test_is_better_lower_score_wins_on_tie() -> None:
    a = EvaluationResult(2, 10.0)
    b = EvaluationResult(2, 20.0)
    assert is_better(a, b)
    assert not is_better(b, a)


def test_is_better_none_incumbent() -> None:
    assert is_better(EvaluationResult(0, 0.0), None)


def test_is_better_objective_ordering() -> None:
    a = EvaluationResult(5, 50.0)
    b = EvaluationResult(4, 10.0)
    assert a.objective < b.objective  # a is better (higher count negated)


def test_evaluate_fails_on_invalid() -> None:
    instance = _make_instance()
    solution = Solution(assignments={"o_unknown": ["r1"]})
    with pytest.raises(ValueError):
        evaluate(instance, solution)
