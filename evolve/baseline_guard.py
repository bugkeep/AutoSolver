"""
基线保护器。

确保新生成的求解器不会严重退化，维持求解质量下限。
对新算法家族的求解器给予更宽松的退化容忍度，
鼓励探索不同算法家族。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evolve.state import SolverRecord


@dataclass
class GuardResult:
    """基线保护判定结果。"""
    accepted: bool                        # 是否通过保护
    reason: str = ""                      # 通过/拒绝的原因
    degradation_percent: float = 0.0      # 退化百分比


def check(
    candidate: SolverRecord,
    baseline: SolverRecord | None,
    config: dict[str, Any] | None = None,
) -> GuardResult:
    """检查候选求解器是否可接受。

    判定规则:
    1. 如果没有基线，总是接受。
    2. 如果候选的分配订单数低于 min_accepted_count，拒绝。
    3. 如果候选来自不同家族，给予更高容忍度（新家族保护）。
    4. 如果候选的分配订单数少于基线，且退化超过阈值，拒绝。
    5. 如果候选的分数退化超过阈值，拒绝。
    6. 否则接受。

    Args:
        candidate: 候选求解器记录。
        baseline: 基线求解器记录（通常是当前最优）。
        config: 基线保护配置。

    Returns:
        GuardResult 判定结果。
    """
    cfg = config or {}
    min_accepted = int(cfg.get("min_accepted_count", 0))
    max_degradation_pct = float(cfg.get("max_degradation_percent", 20))
    family_degradation_pct = float(cfg.get("family_degradation_percent", 50))

    # 没有基线——总是接受
    if baseline is None:
        return GuardResult(accepted=True, reason="无基线，总是接受")

    # 低于最低订单数
    if min_accepted > 0 and candidate.total_accepted < min_accepted:
        return GuardResult(
            accepted=False,
            reason=f"分配订单数 {candidate.total_accepted} 低于最低要求 {min_accepted}",
        )

    # 新家族求解器——使用更宽松的阈值
    is_new_family = (
        candidate.family
        and baseline.family
        and candidate.family != baseline.family
    )
    effective_threshold = family_degradation_pct if is_new_family else max_degradation_pct

    # 订单数检查
    if candidate.total_accepted < baseline.total_accepted:
        diff_pct = _degradation_pct(candidate.total_accepted, baseline.total_accepted)
        if diff_pct > effective_threshold:
            tag = "新家族" if is_new_family else ""
            return GuardResult(
                accepted=False,
                reason=(
                    f"{tag}订单数退化 {diff_pct:.1f}% "
                    f"超过阈值 {effective_threshold}%"
                ).strip(),
                degradation_percent=diff_pct,
            )

    # 分数检查（订单数相同时）
    if candidate.total_accepted == baseline.total_accepted:
        if baseline.total_score > 0:
            diff_pct = _score_degradation_pct(candidate.total_score, baseline.total_score)
            if candidate.total_score > baseline.total_score and diff_pct > effective_threshold:
                tag = "新家族" if is_new_family else ""
                return GuardResult(
                    accepted=False,
                    reason=(
                        f"{tag}分数退化 {diff_pct:.1f}% "
                        f"超过阈值 {effective_threshold}%"
                    ).strip(),
                    degradation_percent=diff_pct,
                )

    return GuardResult(accepted=True, reason="通过基线检查")


def _degradation_pct(new_val: float, old_val: float) -> float:
    """计算相对退化百分比。"""
    if old_val <= 0:
        return 0.0
    return max(0.0, (old_val - new_val) / old_val * 100)


def _score_degradation_pct(new_score: float, old_score: float) -> float:
    """计算分数退化百分比。"""
    if old_score <= 0:
        return 0.0
    return max(0.0, (new_score - old_score) / abs(old_score) * 100)
