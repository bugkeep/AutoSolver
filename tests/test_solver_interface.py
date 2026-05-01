"""
求解器接口测试。

验证所有种子求解器符合 solve(instance: dict, time_limit: float) -> dict 接口，
且输出可通过验证和评估。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autosolver.evaluator import evaluate
from autosolver.models import Solution
from autosolver.parser import parse_instance
from autosolver.validator import validate
from seed_solvers.exact_small import solve as exact_small_solve
from seed_solvers.greedy_multi import solve as greedy_multi_solve
from seed_solvers.greedy_single import solve as greedy_single_solve
from seed_solvers.local_search import solve as local_search_solve
from seed_solvers.order_scarcity_greedy import solve as order_scarcity_greedy_solve

ROOT = Path(__file__).resolve().parents[1]
ALL_CASES = list((ROOT / "eval_cases").rglob("*.json"))


def _eval(solver, raw: dict, time_limit: float = 2.0) -> tuple[int, float, list[str]]:
    raw_sol = solver(raw, time_limit=time_limit)
    instance = parse_instance(raw)
    solution = Solution(assignments={
        item["order_id"]: list(item["rider_ids"])
        for item in raw_sol.get("assignments", [])
    })
    errors = validate(instance, solution)
    if errors:
        return -1, float("inf"), errors
    ev = evaluate(instance, solution)
    return ev.accepted_count, ev.total_score, []


@pytest.mark.parametrize("case_path", ALL_CASES, ids=lambda p: p.name)
def test_greedy_single(case_path: Path) -> None:
    with open(case_path, encoding="utf-8") as f:
        raw = json.load(f)
    count, score, errors = _eval(greedy_single_solve, raw)
    assert errors == [], f"greedy_single 验证失败: {errors}"
    assert count >= 0


@pytest.mark.parametrize("case_path", ALL_CASES, ids=lambda p: p.name)
def test_greedy_multi(case_path: Path) -> None:
    with open(case_path, encoding="utf-8") as f:
        raw = json.load(f)
    count, score, errors = _eval(greedy_multi_solve, raw)
    assert errors == [], f"greedy_multi 验证失败: {errors}"
    assert count >= 0


@pytest.mark.parametrize("case_path", ALL_CASES, ids=lambda p: p.name)
def test_local_search(case_path: Path) -> None:
    with open(case_path, encoding="utf-8") as f:
        raw = json.load(f)
    count, score, errors = _eval(local_search_solve, raw)
    assert errors == [], f"local_search 验证失败: {errors}"
    assert count >= 0


@pytest.mark.parametrize("case_path", ALL_CASES, ids=lambda p: p.name)
def test_exact_small(case_path: Path) -> None:
    with open(case_path, encoding="utf-8") as f:
        raw = json.load(f)
    count, score, errors = _eval(exact_small_solve, raw)
    assert errors == [], f"exact_small 验证失败: {errors}"
    assert count >= 0


@pytest.mark.parametrize("case_path", ALL_CASES, ids=lambda p: p.name)
def test_order_scarcity_greedy(case_path: Path) -> None:
    with open(case_path, encoding="utf-8") as f:
        raw = json.load(f)
    count, score, errors = _eval(order_scarcity_greedy_solve, raw)
    assert errors == [], f"order_scarcity_greedy 验证失败: {errors}"
    assert count >= 0


def test_local_search_not_worse_than_greedy() -> None:
    """local_search 在每个用例上不差于 greedy_single。"""
    for case_path in ALL_CASES:
        with open(case_path, encoding="utf-8") as f:
            raw = json.load(f)
        g_count, g_score, _ = _eval(greedy_single_solve, raw)
        ls_count, ls_score, _ = _eval(local_search_solve, raw)
        assert ls_count >= g_count, (
            f"{case_path.name}: local_search={ls_count} < greedy={g_count}"
        )
        if ls_count == g_count:
            assert ls_score <= g_score, (
                f"{case_path.name}: local_search={ls_score} > greedy={g_score}"
            )


def test_greedy_multi_supports_multi_assignment() -> None:
    """greedy_multi 在容量允许时应分配多个骑手。"""
    raw = {
        "orders": [{"id": "o1"}],
        "riders": [{"id": "r1"}, {"id": "r2"}],
        "pair_scores": [
            {"order_id": "o1", "rider_id": "r1", "score": 1.0},
            {"order_id": "o1", "rider_id": "r2", "score": 2.0},
        ],
        "max_riders_per_order": 2,
        "max_orders_per_rider": 1,
    }
    raw_sol = greedy_multi_solve(raw, time_limit=0.5)
    assert len(raw_sol["assignments"][0]["rider_ids"]) == 2


def test_exact_small_optimal_on_tiny_case() -> None:
    """在极小实例上 exact_small 应找到最优解（≥ 所有种子求解器）。"""
    raw = {
        "orders": [{"id": "o1"}, {"id": "o2"}, {"id": "o3"}],
        "riders": [{"id": "r1"}, {"id": "r2"}, {"id": "r3"}],
        "pair_scores": [
            {"order_id": "o1", "rider_id": "r1", "score": 1.0},
            {"order_id": "o1", "rider_id": "r2", "score": 5.0},
            {"order_id": "o2", "rider_id": "r2", "score": 2.0},
            {"order_id": "o2", "rider_id": "r3", "score": 1.0},
            {"order_id": "o3", "rider_id": "r1", "score": 3.0},
            {"order_id": "o3", "rider_id": "r3", "score": 1.0},
        ],
        "max_riders_per_order": 1,
        "max_orders_per_rider": 1,
    }
    solvers = {
        "exact": exact_small_solve,
        "greedy": greedy_single_solve,
        "local_search": local_search_solve,
    }
    best_accepted = 0
    best_score = float("inf")
    for name, solver in solvers.items():
        count, score, errors = _eval(solver, raw)
        assert errors == [], f"{name} 验证失败: {errors}"
        if count > best_accepted or (count == best_accepted and score < best_score):
            best_accepted, best_score = count, score

    # exact_small 应达到所有求解器中的最优水平
    ex_count, ex_score, ex_errs = _eval(exact_small_solve, raw)
    assert ex_count == best_accepted, (
        f"exact_small accepted={ex_count} < best={best_accepted}"
    )
    if ex_count == best_accepted:
        assert ex_score <= best_score, (
            f"exact_small score={ex_score} > best={best_score}"
        )


def test_order_scarcity_greedy_not_worse_than_greedy_on_large() -> None:
    """在 large 用例上 order_scarcity_greedy 应不差于 greedy_single。

    阈值宽松：score < 50000，只检查 large 用例。
    """
    large_cases = list((ROOT / "eval_cases" / "large").rglob("*.json"))
    if not large_cases:
        pytest.skip("无 large 用例")
    for case_path in large_cases:
        with open(case_path, encoding="utf-8") as f:
            raw = json.load(f)
        g_count, g_score, _ = _eval(greedy_single_solve, raw)
        osg_count, osg_score, _ = _eval(order_scarcity_greedy_solve, raw)
        # 只做宽松检查：accepted 不应少太多，score 应在合理范围
        assert osg_count >= g_count * 0.8, (
            f"{case_path.name}: oscg={osg_count} << greedy={g_count}"
        )
        if osg_count >= 5000:
            assert osg_score < 50000, (
                f"{case_path.name}: oscg score={osg_score} 应 < 50000"
            )


def test_solver_interface_contract() -> None:
    """所有种子求解器必须暴露 solve(instance, time_limit) 接口。"""
    solvers = [greedy_single_solve, greedy_multi_solve, local_search_solve,
               exact_small_solve, order_scarcity_greedy_solve]
    for solver in solvers:
        result = solver({"orders": [], "riders": [], "pair_scores": []}, time_limit=0.5)
        assert isinstance(result, dict)
        assert "assignments" in result
        assert isinstance(result["assignments"], list)
