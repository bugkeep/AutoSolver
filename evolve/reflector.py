"""
反思器。

分析演化过程中的成功与失败模式，生成策略建议。
可以在 LLM 模式下调用外部模型做深度反思，
也可以在本地基于规则做快速总结。
"""

from __future__ import annotations

import json
from typing import Any

from evolve.state import EvolutionState


def analyze(state: EvolutionState) -> str:
    """基于演化历史做本地规则分析。

    Returns:
        反思文本（中文）。
    """
    notes: list[str] = []

    # 1. 进度分析
    if len(state.history) == 0:
        notes.append("尚未生成任何求解器变体。")
        return "\n".join(notes)

    notes.append(f"已评估 {len(state.history)} 个求解器变体。")

    # 2. 改进统计
    if state.improvements:
        notes.append(f"共发生 {len(state.improvements)} 次改进。")
        latest = state.improvements[-1]
        notes.append(
            f"最近一次改进在第 {latest['generation']} 代："
            f"订单数 {latest['old_accepted']} → {latest['new_accepted']}，"
            f"分数 {latest['old_score']} → {latest['new_score']}。"
        )
    else:
        notes.append("暂未发生改进。建议尝试不同变异策略或增加探索。")

    # 3. 失败分析
    if state.total_compile_errors > 0:
        notes.append(
            f"编译错误 {state.total_compile_errors} 次"
            f"（占比 {state.total_compile_errors / max(1, len(state.history)) * 100:.0f}%）。"
        )
        if state.total_compile_errors / max(1, len(state.history)) > 0.3:
            notes.append("编译错误率偏高，建议降低 LLM temperature 或简化 prompt。")

    if state.total_validation_failures > 0:
        notes.append(
            f"验证失败 {state.total_validation_failures} 次。"
            "建议在 prompt 中更强调约束条件。"
        )

    # 4. 收敛判断
    if len(state.improvements) >= 3:
        recent_improvements = state.improvements[-3:]
        deltas = [imp["delta_accepted"] for imp in recent_improvements]
        if all(d == 0 for d in deltas):
            notes.append("最近 3 次改进仅涉及分数优化，订单数已收敛。可考虑增加用例规模。")

    # 5. 家族分析
    from evolve.observation import compute_family_summary
    families = compute_family_summary(state)
    if len(families) >= 2:
        fam_list = sorted(families.keys())
        notes.append(f"当前覆盖 {len(families)} 个算法家族: {', '.join(fam_list)}。")
        # 找出各家族与全局最优的差距
        if state.best_solver:
            for fam in fam_list:
                info = families[fam]
                gap = state.best_solver.total_accepted - info["accepted"]
                if gap > 0:
                    notes.append(
                        f"家族 [{fam}] 最优 (accepted={info['accepted']}) "
                        f"落后全局最优 {gap} 个订单。"
                    )
        # 只有 1-2 个家族时建议探索更多
        if len(families) <= 2:
            notes.append("家族覆盖较少，建议切换到未探索的种子求解器家族。")

    # 6. 时间预算
    remaining = state.budget_remaining_seconds()
    if remaining < 60:
        notes.append(f"剩余时间仅 {remaining:.0f} 秒，建议在当前最优求解器基础上做少量微调。")
    else:
        notes.append(f"剩余时间 {remaining / 60:.1f} 分钟，仍有探索空间。")

    return "\n".join(f"- {n}" for n in notes)


def deep_reflection(state: EvolutionState, client: Any = None) -> str:
    """使用 LLM 做深度反思（需要 LLM 客户端）。

    Args:
        state: 当前演化状态。
        client: LLM 客户端实例。为 None 时退回本地规则分析。

    Returns:
        反思文本。
    """
    if client is None:
        return analyze(state)

    from evolve.prompt_sampler import build_reflection_prompt

    best = state.best_solver
    if best is None:
        return analyze(state)

    # 构造近期记录摘要
    recent = state.history[-10:]
    recent_str = json.dumps(
        [{"name": r.name, "accepted": r.total_accepted, "score": r.total_score}
         for r in recent],
        ensure_ascii=False,
        indent=2,
    )

    # 构造失败统计
    failures = {
        "compile_errors": state.total_compile_errors,
        "validation_failures": state.total_validation_failures,
        "total_llm_calls": state.total_llm_calls,
        "total_improvements": len(state.improvements),
    }

    prompt = build_reflection_prompt(
        best_solver_name=best.name,
        best_accepted=best.total_accepted,
        best_score=best.total_score,
        recent_runs=recent_str,
        failure_stats=json.dumps(failures, ensure_ascii=False),
    )

    response = client.generate(
        "你是一位算法优化专家。用中文简洁回答。",
        prompt,
    )
    return response.content if response.content else analyze(state)
