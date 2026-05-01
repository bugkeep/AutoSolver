"""
LLM 客户端工厂。

支持两种使用方式：
1. 从 api_config.yaml 加载（推荐）——集中管理 API key、模型名、路由策略
2. 从字典创建（向后兼容）——直接传入 provider/model/api_key 等字段
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evolve.llm_clients.base import BaseLLMClient

# api_config.yaml 的默认路径
API_CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs" / "api_config.yaml"


# ---------------------------------------------------------------------------
# 方式 1：从 api_config.yaml 加载（推荐）
# ---------------------------------------------------------------------------

def _load_api_config(path: str | Path | None = None) -> dict[str, Any]:
    """加载 api_config.yaml。"""
    import yaml
    filepath = Path(path) if path else API_CONFIG_PATH
    if not filepath.exists():
        raise FileNotFoundError(
            f"API 配置文件不存在: {filepath}\n"
            f"请创建 configs/api_config.yaml 文件。"
        )
    with open(filepath, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _resolve_provider_config(
    provider_name: str,
    model_level: str,
    api_cfg: dict[str, Any],
) -> dict[str, Any]:
    """根据 provider 名称和 model 级别解析出完整的客户端配置。

    Args:
        provider_name: "anthropic" | "openai" | "ollama"
        model_level: "default" | "cheap"
        api_cfg: 从 api_config.yaml 加载的完整配置

    Returns:
        可用于 create_client() 的配置字典。
    """
    providers = api_cfg.get("providers", {})
    defaults = api_cfg.get("defaults", {})

    if provider_name not in providers:
        raise ValueError(f"api_config.yaml 中没有 provider: {provider_name}")

    p_cfg = providers[provider_name]
    models = p_cfg.get("models", {})

    model_name = models.get(model_level, models.get("default", ""))

    # 温度与 max_tokens：优先用 provider 级别，其次用 defaults
    temperature = float(p_cfg.get("temperature",
                        defaults.get("temperature", 0.7)))
    max_tokens = int(p_cfg.get("max_tokens",
                     defaults.get("max_tokens", 4096)))

    return {
        "provider": provider_name,
        "model": model_name,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "api_key": p_cfg.get("api_key", ""),
        "base_url": p_cfg.get("base_url", ""),
    }


def create_client_from_api_config(
    task: str = "mutate",
    api_config_path: str | Path | None = None,
    fallback_index: int = 0,
) -> BaseLLMClient | None:
    """从 api_config.yaml 创建 LLM 客户端（推荐使用）。

    根据 task 类型查 api_config.yaml 中的 task_routing，
    自动选择对应的 provider 和 model 级别。

    Args:
        task: 任务类型。
        api_config_path: api_config.yaml 的路径，默认 configs/api_config.yaml
        fallback_index: 备选链索引。0=主 provider；1+=依次尝试 fallback_chain

    Returns:
        LLM 客户端实例，或 None（全部不可用）。
    """
    api_cfg = _load_api_config(api_config_path)

    # Dry-run 检测
    if api_cfg.get("dry_run"):
        _log("ROUTE", task, "dry_run 模式，跳过")
        return None

    task_routing = api_cfg.get("task_routing", {})
    fallback_chain = api_cfg.get("fallback_chain", [])

    # 确定 provider 和 model_level
    if fallback_index == 0:
        routing = task_routing.get(task, task_routing.get("mutate", {}))
        provider_name = routing.get("provider", "ollama")
        model_level = routing.get("model_level", "default")
        label = "主"
    else:
        idx = fallback_index - 1
        if idx >= len(fallback_chain):
            _log("ROUTE", task, "备选链耗尽，无可用 provider")
            return None
        fb = fallback_chain[idx]
        provider_name = fb.get("provider", "ollama")
        model_level = fb.get("model_level", "default")
        label = f"备选[{idx + 1}]"

    client_cfg = _resolve_provider_config(provider_name, model_level, api_cfg)

    model = client_cfg.get("model", "?")
    _log("ROUTE", task, f"{label}路由 → provider={provider_name}, model={model}")

    try:
        client = create_client(client_cfg)
        _log("CREATE", task, f"成功: {client.__class__.__name__}(model={client.model})")
        return client
    except Exception as e:
        _log("CREATE", task, f"失败: {e}")
        if fallback_index < len(fallback_chain):
            _log("ROUTE", task, "尝试下一个备选...")
            return create_client_from_api_config(
                task=task,
                api_config_path=api_config_path,
                fallback_index=fallback_index + 1,
            )
        return None


def _log(phase: str, task: str, msg: str) -> None:
    """输出模型路由日志。"""
    print(f"  [LLM] [{phase}] [{task}] {msg}")


def route_with_fallback(
    task: str = "mutate",
    api_config_path: str | Path | None = None,
    max_retries: int = 2,
) -> BaseLLMClient | None:
    """带完整备选链的模型路由。

    依次尝试 task_routing 指定的主 provider → fallback_chain 中的备选 provider，
    直到成功创建客户端或全部失败。

    Args:
        task: 任务类型。
        api_config_path: api_config.yaml 路径。
        max_retries: 最多尝试几个备选（不含主 provider）。

    Returns:
        LLM 客户端实例或 None。
    """
    for attempt in range(max_retries + 1):
        client = create_client_from_api_config(
            task=task,
            api_config_path=api_config_path,
            fallback_index=attempt,
        )
        if client is not None:
            return client
    return None


# ---------------------------------------------------------------------------
# 方式 2：从字典创建（向后兼容）
# ---------------------------------------------------------------------------

def create_client(config: dict[str, Any]) -> BaseLLMClient:
    """根据配置字典创建 LLM 客户端。

    配置格式:
        {
            "provider": "ollama",
            "model": "deepseek-r1:7b",
            "temperature": 0.7,
            "max_tokens": 4096,
            "api_key": "ollama",        # 可选
            "base_url": "http://localhost:11434/v1"  # openai/ollama 时使用
        }

    支持的 provider: anthropic, openai, ollama
    """
    provider = config.get("provider", "ollama")
    model = config.get("model", "")
    temperature = float(config.get("temperature", 0.7))
    max_tokens = int(config.get("max_tokens", 4096))
    api_key = config.get("api_key")
    base_url = config.get("base_url")

    if provider == "anthropic":
        from evolve.llm_clients.anthropic_client import AnthropicClient
        return AnthropicClient(
            model=model or "claude-sonnet-4-6",
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
            base_url=base_url or "",
        )

    elif provider == "openai":
        from evolve.llm_clients.openai_client import OpenAIClient
        return OpenAIClient(
            model=model or "gpt-4o",
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
            base_url=base_url,
        )

    elif provider == "ollama":
        from evolve.llm_clients.ollama_client import OllamaClient
        return OllamaClient(
            model=model or "deepseek-r1:7b",
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=base_url or "http://localhost:11434/v1",
        )

    else:
        raise ValueError(f"不支持的 LLM provider: {provider}，可选: anthropic, openai, ollama")
