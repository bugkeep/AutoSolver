"""
模型路由器。

从 api_config.yaml 读取任务路由策略，选择合适的 LLM 模型。
- mutate: 使用最强模型（api_config 中 task_routing.mutate 指定的 provider + model_level）
- repair_*/reflect/summarize: 使用便宜模型
- 主 provider 不可用时自动按 fallback_chain 切换
"""

from __future__ import annotations

from typing import Any

from evolve.llm_clients.base import BaseLLMClient
from evolve.llm_clients.factory import route_with_fallback


def route(
    task: str,
    config: dict[str, Any],
    fallback_index: int = 0,
) -> BaseLLMClient | None:
    """根据任务类型路由到合适的 LLM 客户端。

    优先使用 api_config.yaml 中的 task_routing 配置。
    如果 api_config.yaml 不存在，回退到旧方式（从 config['llm'] 读取）。

    Args:
        task: 任务类型 (mutate, repair_compile, repair_validation, reflect, summarize)
        config: 完整配置字典（可能包含 'api_config_path' 指向 api_config.yaml）
        fallback_index: 备选索引（用于重试）

    Returns:
        LLM 客户端实例，或 None（dry-run 模式或所有 provider 不可用）
    """
    # Dry-run 模式
    if config.get("evolution", {}).get("dry_run", False):
        return None

    # 方式 1：从 api_config.yaml（推荐）
    api_config_path = config.get("api_config_path", None)
    try:
        # 用新的 api_config 路由
        return route_with_fallback(
            task=task,
            api_config_path=api_config_path,
            max_retries=len(
                _load_fallback_chain(api_config_path)
            ),
        )
    except FileNotFoundError:
        pass  # api_config.yaml 不存在，回退到旧方式

    # 方式 2：回退——从 evolution config 的 llm 字段读取（向后兼容）
    return _route_from_evolution_config(task, config, fallback_index)


def _load_fallback_chain(api_config_path: str | None = None) -> list:
    """加载备选链。"""
    import yaml
    from pathlib import Path

    filepath = Path(api_config_path) if api_config_path else (
        Path(__file__).resolve().parents[2] / "configs" / "api_config.yaml"
    )
    if filepath.exists():
        with open(filepath, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        return cfg.get("fallback_chain", [])
    return []


def _route_from_evolution_config(
    task: str,
    config: dict[str, Any],
    fallback_index: int = 0,
) -> BaseLLMClient | None:
    """从 evolution config 的 llm 字段构造客户端（旧方式，向后兼容）。"""
    from evolve.llm_clients.factory import create_client

    llm_cfg = config.get("llm", {})

    cheap_tasks = {"repair_compile", "repair_validation", "reflect", "summarize"}
    if task in cheap_tasks and fallback_index == 0:
        fallbacks = llm_cfg.get("fallback", [])
        if fallbacks:
            fb = fallbacks[0]
            merged = {**llm_cfg, **fb}
            merged.pop("fallback", None)
            return create_client(merged)

    if fallback_index > 0:
        fallbacks = llm_cfg.get("fallback", [])
        idx = fallback_index - 1
        if idx < len(fallbacks):
            fb = fallbacks[idx]
            merged = {**llm_cfg, **fb}
            merged.pop("fallback", None)
            return create_client(merged)
        return None

    try:
        return create_client(llm_cfg)
    except Exception:
        fallbacks = llm_cfg.get("fallback", [])
        if fallbacks:
            try:
                return create_client({**llm_cfg, **fallbacks[0], "fallback": None})
            except Exception:
                return None
        return None


def route_with_retry(
    task: str,
    config: dict[str, Any],
    max_retries: int = 2,
) -> BaseLLMClient | None:
    """带重试的模型路由。"""
    for attempt in range(max_retries + 1):
        client = route(task, config, fallback_index=attempt)
        if client is not None:
            return client
    return None
