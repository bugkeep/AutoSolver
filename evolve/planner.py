"""
规划器。

根据当前状态决定下一轮的行动策略：
- 继续变异当前最优求解器
- 切换到不同家族的种子求解器
- 使用不同的 LLM 模型
- 改变温度/参数
- 终止演化
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evolve.state import EvolutionState, SolverRecord


@dataclass
class Plan:
    """单轮行动规划。"""
    action: str                                    # "mutate" | "repair" | "switch_parent" | "stop"
    parent_solver_name: str = ""                   # 父求解器模块名
    llm_config: dict[str, Any] | None = None       # 覆盖 LLM 配置
    reason: str = ""                               # 决策理由
    temperature_multiplier: float = 1.0            # 温度乘数


def decide(state: EvolutionState) -> Plan:
    """基于当前状态决定下一步行动。

    决策逻辑:
    1. 时间/代数耗尽 → 停止
    2. 上一轮有编译错误 → 修复
    3. 连续多轮无改进 → 切换不同家族的求解器或提高温度
    4. 正常情况 → 继续变异当前最优
    """
    cfg = state.config
    max_gens = cfg.get("evolution", {}).get("max_generations", 10)

    # 1. 终止条件
    if state.should_stop:
        return Plan(action="stop", reason=state.stop_reason)

    if state.generation > max_gens:
        return Plan(action="stop", reason=f"达到最大代数 {max_gens}")

    if state.budget_remaining_seconds() <= 0:
        return Plan(action="stop", reason="时间预算耗尽")

    # 2. 上一轮有编译错误 → 修复
    if state.current_compile_error:
        return Plan(
            action="repair",
            parent_solver_name=(
                state.current_parent.name if state.current_parent
                else state.best_solver.name if state.best_solver
                else ""
            ),
            reason=f"上一轮编译错误: {state.current_compile_error[:80]}",
        )

    # 3. 连续无改进检测
    no_improvement_streak = _count_no_improvement_streak(state)

    if no_improvement_streak >= 3:
        # 切换到不同家族的求解器
        diverse_parent = _pick_diverse_parent(state)
        current_family = _get_family(state, state.best_solver.name) if state.best_solver else ""
        new_family = _get_family(state, diverse_parent)
        return Plan(
            action="switch_parent",
            parent_solver_name=diverse_parent,
            reason=(
                f"连续 {no_improvement_streak} 轮无改进，"
                f"从家族 {current_family} 切换到家族 {new_family}"
            ),
        )

    if no_improvement_streak >= 2:
        # 提高探索性
        return Plan(
            action="mutate",
            parent_solver_name=(
                state.best_solver.name if state.best_solver else state.seed_solvers[0]
            ),
            temperature_multiplier=1.3,
            reason=f"连续 {no_improvement_streak} 轮无改进，提高温度",
        )

    # 4. 正常变异
    parent = state.best_solver.name if state.best_solver else state.seed_solvers[0]
    return Plan(
        action="mutate",
        parent_solver_name=parent,
        reason="正常变异",
    )


def _count_no_improvement_streak(state: EvolutionState) -> int:
    """计算连续无改进的代数。"""
    if not state.improvements:
        return state.generation
    last_improvement_gen = state.improvements[-1]["generation"]
    return state.generation - last_improvement_gen


def _get_family(state: EvolutionState, solver_name: str) -> str:
    """从历史记录或种群中查找求解器的家族。"""
    for r in state.history:
        if r.name == solver_name:
            return r.family or "unknown"
    for r in state.population:
        if r.name == solver_name:
            return r.family or "unknown"
    return "unknown"


def _best_by_family(state: EvolutionState) -> dict[str, SolverRecord]:
    """返回每个家族的最优求解器记录。"""
    best: dict[str, SolverRecord] = {}
    for r in state.history:
        f = r.family or "unknown"
        if f not in best:
            best[f] = r
        else:
            prev = best[f]
            if r.total_accepted != prev.total_accepted:
                if r.total_accepted > prev.total_accepted:
                    best[f] = r
            elif r.total_score < prev.total_score:
                best[f] = r
    return best


def _pick_diverse_parent(state: EvolutionState) -> str:
    """选择一个与当前最优不同家族的父求解器。

    优先从 population 中选择，其次从 history，最后回退到 seed_solvers。
    按 (accepted 降序, score 升序) 排序。
    """
    current_family = _get_family(state, state.best_solver.name) if state.best_solver else ""

    # 候选源：population > history
    source = state.population if state.population else state.history

    # 收集不同家族的候选: (name, family, accepted, score)
    diverse_candidates: list[tuple[str, str, int, float]] = []

    seen: set[str] = set()
    for r in source:
        if r.name in seen:
            continue
        seen.add(r.name)
        f = r.family or "unknown"
        if f != current_family and r.total_accepted > 0:
            diverse_candidates.append((r.name, f, r.total_accepted, r.total_score))

    if diverse_candidates:
        # 按 accepted 降序，同 accepted 时按 score 升序
        diverse_candidates.sort(key=lambda x: (-x[2], x[3]))
        return diverse_candidates[0][0]

    # 回退：从种子求解器中选择不同家族的
    seeds = state.seed_solvers
    for s in seeds:
        f = _get_family(state, s)
        if f != current_family:
            return s

    return seeds[0] if seeds else "seed_solvers.greedy_single"


def _pick_alternative_seed(state: EvolutionState) -> str:
    """选择一个与当前最优不同的种子求解器。"""
    seeds = state.seed_solvers
    if not seeds:
        return "seed_solvers.greedy_single"

    current_best = state.best_solver.name if state.best_solver else ""
    available = [s for s in seeds if s != current_best]
    if available:
        return available[0]
    return seeds[0]
