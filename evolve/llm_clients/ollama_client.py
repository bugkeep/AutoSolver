"""
Ollama 本地模型客户端（OpenAI-compatible API）。
"""

from __future__ import annotations

from evolve.llm_clients.openai_client import OpenAIClient


class OllamaClient(OpenAIClient):
    """通过 Ollama 的 OpenAI-compatible 接口调用本地模型。

    Ollama 默认 base_url 为 http://localhost:11434/v1 。
    """

    def __init__(
        self,
        model: str = "qwen3:latest",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "ollama",  # Ollama 不需要真实 key，但 SDK 要求非空
    ):
        super().__init__(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
            base_url=base_url,
        )
