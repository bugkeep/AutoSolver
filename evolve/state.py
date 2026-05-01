"""
演化状态管理。

维护整个演化流程的全局状态，包括：
- 当前代数、时间信息
- 当前最优求解器
- 每轮运行记录
- 求解器谱系（parent-child 关系）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SolverRecord:
    """单个求解器的记录。"""
    name: str                                  # 模块名，如 "seed_solvers.greedy_single"
    code: str = ""                             # 源代码
    parent: str | None = None                  # 父求解器名称
    generation: int = 0                        # 产生于第几代
    total_accepted: int = 0                    # 在所有用例上的总分配订单数
    total_score: float = float("inf")          # 总分数
    cases_passed: int = 0                      # 通过的用例数
    cases_failed: int = 0                      # 失败的用例数
    per_case: list[dict[str, Any]] = field(default_factory=list)  # 每个用例的详细结果
    family: str = ""                            # 算法家族: greedy_pair, greedy_multi, local_search, oracle_exact, generated
    mutation_type: str = ""                     # 变异类型: seed, mutate, repair_compile, repair_validation
    tags: list[str] = field(default_factory=list)  # 标签（如 "new_family", "improvement"）


@dataclass
class EvolutionState:
    """演化流程的全局状态。

    在整个 controller 生命周期中传递，各模块读取/写入此对象。
    """
    # 配置
    config: dict[str, Any] = field(default_factory=dict)

    # 时间
    generation: int = 0
    started_at: float = 0.0
    budget_used_seconds: float = 0.0

    # 求解器
    seed_solvers: list[str] = field(default_factory=list)      # 种子求解器名称列表
    best_solver: SolverRecord | None = None                     # 当前最优
    population: list[SolverRecord] = field(default_factory=list)  # 当前种群
    history: list[SolverRecord] = field(default_factory=list)   # 所有被评估过的求解器

    # 当前轮
    current_parent: SolverRecord | None = None
    current_child_code: str = ""
    current_child_name: str = ""
    current_compile_error: str = ""
    current_generation_error: str = ""     # 当前轮的 error_type (EMPTY_OUTPUT/NO_CODE/TRUNCATED/...)
    current_generation_error_reason: str = ""
    current_validation_errors: list[str] = field(default_factory=list)

    # 统计
    total_llm_calls: int = 0
    total_compile_errors: int = 0
    total_validation_failures: int = 0
    improvements: list[dict[str, Any]] = field(default_factory=list)

    # 反思
    reflection_notes: list[str] = field(default_factory=list)
    planner_notes: list[str] = field(default_factory=list)

    # 终止条件
    should_stop: bool = False
    stop_reason: str = ""

    def elapsed_seconds(self) -> float:
        """返回从启动到现在的耗时（秒）。"""
        import time
        return time.monotonic() - self.started_at

    def budget_remaining_seconds(self) -> float:
        """返回剩余时间预算（秒）。"""
        total_budget = self.config.get("evolution", {}).get("time_budget_minutes", 30) * 60
        return max(0.0, total_budget - self.elapsed_seconds())

    def is_better_than_best(self, accepted: int, score: float) -> bool:
        """判断一组 (accepted, score) 是否优于当前最优。"""
        if self.best_solver is None:
            return True
        if accepted != self.best_solver.total_accepted:
            return accepted > self.best_solver.total_accepted
        return score < self.best_solver.total_score

    def mark_improvement(self, parent_name: str, child_name: str,
                         old_accepted: int, new_accepted: int,
                         old_score: float, new_score: float) -> None:
        """记录一次改进。"""
        self.improvements.append({
            "generation": self.generation,
            "parent": parent_name,
            "child": child_name,
            "old_accepted": old_accepted,
            "new_accepted": new_accepted,
            "old_score": old_score,
            "new_score": new_score,
            "delta_accepted": new_accepted - old_accepted,
            "delta_score": round(new_score - old_score, 4),
        })

    def summary(self) -> dict[str, Any]:
        """返回状态摘要（用于日志/展示）。"""
        return {
            "generation": self.generation,
            "elapsed_seconds": round(self.elapsed_seconds(), 1),
            "budget_remaining_seconds": round(self.budget_remaining_seconds(), 1),
            "total_llm_calls": self.total_llm_calls,
            "total_compile_errors": self.total_compile_errors,
            "total_validation_failures": self.total_validation_failures,
            "population_size": len(self.population),
            "history_size": len(self.history),
            "improvements": len(self.improvements),
            "best_solver": (
                {
                    "name": self.best_solver.name,
                    "accepted": self.best_solver.total_accepted,
                    "score": self.best_solver.total_score,
                }
                if self.best_solver else None
            ),
        }
