"""
LLM 变异器。

通过 LLM 生成求解器代码变体。支持：
- 主变异（mutate）：生成新的求解器代码
- 编译修复（repair_compile）：修复无法运行的代码
- 验证修复（repair_validation）：修复输出不合法的代码
"""

from __future__ import annotations

from typing import Any

from evolve.llm_clients.base import BaseLLMClient
from evolve.prompt_sampler import (
    build_mutate_prompt,
    build_repair_compile_prompt,
    build_repair_validation_prompt,
)


# 系统提示词——用于所有代码生成请求
SYSTEM_PROMPT = (
    "你是一位精通 Python 和组合优化的算法工程师。"
    "你只输出有效的 Python 代码，不包含任何解释、注释或 markdown 标记。"
    "代码必须包含 def solve(instance: dict, time_limit: float) -> dict 函数。"
)


def mutate_solver(
    client: BaseLLMClient,
    parent_code: str,
    accepted_count: int,
    total_score: float,
    passed: int,
    total_cases: int,
    example_case: str,
    failed_cases: str = "",
    *,
    compact: bool = False,
) -> tuple[str, dict[str, Any]]:
    """调用 LLM 生成一个新的求解器变体。

    Args:
        compact: True 时使用精简 prompt（适合 7B 级本地模型）。

    Returns:
        (生成的代码, 响应元数据) 元组。
    """
    user_prompt = build_mutate_prompt(
        parent_code=parent_code,
        accepted_count=accepted_count,
        total_score=total_score,
        passed=passed,
        total_cases=total_cases,
        example_case=example_case,
        failed_cases=failed_cases,
        compact=compact,
    )
    response = client.generate(SYSTEM_PROMPT, user_prompt)
    return response.content, {
        "model": response.model,
        "usage": response.usage,
        "finish_reason": response.finish_reason,
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": user_prompt,
        "reasoning": response.reasoning,
    }


def repair_compile_error(
    client: BaseLLMClient,
    solver_code: str,
    error_message: str,
    example_case: str,
) -> tuple[str, dict[str, Any]]:
    """调用 LLM 修复编译/运行错误。"""
    user_prompt = build_repair_compile_prompt(
        solver_code=solver_code,
        error_message=error_message,
        example_case=example_case,
    )
    response = client.generate(SYSTEM_PROMPT, user_prompt)
    return response.content, {
        "model": response.model,
        "usage": response.usage,
        "finish_reason": response.finish_reason,
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": user_prompt,
        "reasoning": response.reasoning,
    }


def repair_validation_error(
    client: BaseLLMClient,
    solver_code: str,
    validation_errors: str,
    example_case: str,
) -> tuple[str, dict[str, Any]]:
    """调用 LLM 修复验证错误。"""
    user_prompt = build_repair_validation_prompt(
        solver_code=solver_code,
        validation_errors=validation_errors,
        example_case=example_case,
    )
    response = client.generate(SYSTEM_PROMPT, user_prompt)
    return response.content, {
        "model": response.model,
        "usage": response.usage,
        "finish_reason": response.finish_reason,
        "system_prompt": SYSTEM_PROMPT,
        "user_prompt": user_prompt,
        "reasoning": response.reasoning,
    }
