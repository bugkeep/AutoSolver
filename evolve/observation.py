"""
观察器。

收集和汇总演化过程中的观察数据，生成可读的报告。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evolve.state import EvolutionState, SolverRecord


def observe_generation(state: EvolutionState, results: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总当前代的观察数据。

    Returns:
        {
            "generation": int,
            "solver_name": str,
            "total_accepted": int,
            "total_score": float,
            "passed": int,
            "failed": int,
            "errors": [...],
            "is_improvement": bool,
            "best_so_far": {...}
        }
    """
    passed = sum(1 for r in results if r["accepted_count"] >= 0)
    failed = len(results) - passed
    total_accepted = sum(r["accepted_count"] for r in results if r["accepted_count"] >= 0)
    total_score = sum(r["total_score"] for r in results if r["accepted_count"] >= 0)
    errors = [r["error"] for r in results if r.get("error")]

    is_better = state.is_better_than_best(total_accepted, total_score)

    return {
        "generation": state.generation,
        "solver_name": state.current_child_name or "unknown",
        "total_accepted": total_accepted,
        "total_score": total_score,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "is_improvement": is_better,
        "best_so_far": (
            {
                "name": state.best_solver.name,
                "accepted": state.best_solver.total_accepted,
                "score": state.best_solver.total_score,
            }
            if state.best_solver else None
        ),
    }


def format_generation_report(obs: dict[str, Any]) -> str:
    """将观察数据格式化为可读的文本报告。"""
    status = "[BETTER]" if obs["is_improvement"] else "[SAME]"
    lines = [
        f"--- Generation {obs['generation']} {status} ---",
        f"  Solver: {obs['solver_name']}",
        f"  Accepted: {obs['total_accepted']}, Score: {obs['total_score']:.1f}",
        f"  Passed: {obs['passed']}/{obs['passed'] + obs['failed']}",
    ]
    if obs["errors"]:
        lines.append(f"  Errors ({len(obs['errors'])}):")
        for e in obs["errors"][:3]:
            lines.append(f"    - {e[:100]}")
    if obs["best_so_far"]:
        b = obs["best_so_far"]
        lines.append(f"  Best so far: {b['name']} (accepted={b['accepted']}, score={b['score']:.1f})")
    return "\n".join(lines)


def compute_family_summary(state: EvolutionState) -> dict[str, dict[str, Any]]:
    """计算各家族的最优表现摘要。

    Returns:
        {family: {"name": str, "accepted": int, "score": float, "generation": int}}
    """
    best: dict[str, dict[str, Any]] = {}
    for r in state.history:
        f = r.family or "unknown"
        if f not in best:
            best[f] = {"name": r.name, "accepted": r.total_accepted,
                       "score": r.total_score, "generation": r.generation}
        else:
            prev = best[f]
            if r.total_accepted != prev["accepted"]:
                if r.total_accepted > prev["accepted"]:
                    best[f] = {"name": r.name, "accepted": r.total_accepted,
                               "score": r.total_score, "generation": r.generation}
            elif r.total_score < prev["score"]:
                best[f] = {"name": r.name, "accepted": r.total_accepted,
                           "score": r.total_score, "generation": r.generation}
    return best


def compute_oracle_gap(
    state: EvolutionState,
    child_results: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """计算候选求解器与 oracle (exact_small) 在小规模用例上的差距。

    仅在 small 子集上有意义。从历史记录中查找 exact_small 的评测结果作为 oracle。

    Returns:
        {
            "oracle_name": str,
            "compared_cases": int,
            "total_accepted_gap": int,    # oracle - candidate (正数 = 落后)
            "total_score_gap": float,     # candidate - oracle, 仅当 accepted 相同时有意义
            "per_case": [...]
        }
        如果找不到 oracle 基线则返回 None。
    """
    # 查找 exact_small 的评测记录
    oracle_record = None
    for r in state.history:
        if r.family == "oracle_exact":
            oracle_record = r
            break
    if oracle_record is None or not oracle_record.per_case:
        return None

    # 建立 oracle 结果索引: instance_path → oracle result
    oracle_map: dict[str, dict[str, Any]] = {}
    for pc in oracle_record.per_case:
        oracle_map[pc["instance"]] = pc

    gaps: list[dict[str, Any]] = []
    total_accepted_gap = 0
    total_score_gap = 0.0
    compared = 0

    for cr in child_results:
        inst = cr["instance"]
        if inst not in oracle_map:
            continue
        oracle = oracle_map[inst]
        # 只比较双方都成功求解的用例
        if cr["accepted_count"] < 0 or oracle["accepted_count"] < 0:
            continue

        a_gap = oracle["accepted_count"] - cr["accepted_count"]
        total_accepted_gap += a_gap
        compared += 1

        if cr["accepted_count"] == oracle["accepted_count"]:
            s_gap = cr["total_score"] - oracle["total_score"]
            total_score_gap += s_gap
        else:
            s_gap = None

        gaps.append({
            "instance": Path(inst).name if "instance" in cr else inst,
            "candidate_accepted": cr["accepted_count"],
            "oracle_accepted": oracle["accepted_count"],
            "accepted_gap": a_gap,
            "score_gap": s_gap,
        })

    if compared == 0:
        return None

    avg_accepted_gap = total_accepted_gap / compared if compared > 0 else 0
    avg_score_gap = total_score_gap / compared if compared > 0 else 0

    return {
        "oracle_name": oracle_record.name,
        "compared_cases": compared,
        "total_accepted_gap": total_accepted_gap,
        "avg_accepted_gap": round(avg_accepted_gap, 2),
        "total_score_gap": round(total_score_gap, 4),
        "avg_score_gap": round(avg_score_gap, 4),
        "per_case": gaps,
    }


def format_oracle_gap(gap: dict[str, Any] | None) -> str:
    """格式化 oracle gap 为可读文本。"""
    if gap is None:
        return "  [oracle gap] 无 oracle 基线数据"
    lines = [
        f"  --- Oracle Gap (vs {gap['oracle_name']}) ---",
        f"  比较用例: {gap['compared_cases']}",
        f"  accepted 差距: {gap['total_accepted_gap']} "
        f"(avg {gap['avg_accepted_gap']}/case)",
        f"  score 差距 (accepted 相同时): {gap['total_score_gap']:.4f} "
        f"(avg {gap['avg_score_gap']:.4f}/case)",
    ]
    return "\n".join(lines)


def format_family_summary(state: EvolutionState) -> str:
    """格式化家族摘要为可读文本。"""
    families = compute_family_summary(state)
    if not families:
        return "  (无家族数据)"

    lines = ["  --- 各家族最优 ---"]
    for family in sorted(families.keys()):
        info = families[family]
        lines.append(
            f"  [{family}] {info['name']}: "
            f"accepted={info['accepted']}, score={info['score']:.1f} "
            f"(gen {info['generation']})"
        )
    return "\n".join(lines)
