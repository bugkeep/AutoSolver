"""
OpenAI API 客户端（兼容任何 OpenAI-compatible 接口）。
"""

from __future__ import annotations

import os

from evolve.llm_clients.base import BaseLLMClient, LLMResponse


class OpenAIClient(BaseLLMClient):
    """通过 OpenAI SDK 调用 GPT 系列模型（兼容 vLLM / local 等接口）。"""

    def __init__(
        self,
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        super().__init__(model=model, temperature=temperature, max_tokens=max_tokens)
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL")

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        from openai import OpenAI

        client_kwargs = {"api_key": self.api_key}
        if self.base_url:
            client_kwargs["base_url"] = self.base_url

        client = OpenAI(**client_kwargs)
        response = client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        choice = response.choices[0]
        msg = choice.message
        # reasoning_content 可能存在于某些兼容接口（如 DeepSeek R1）
        reasoning = getattr(msg, "reasoning_content", "") or ""
        return LLMResponse(
            content=msg.content or "",
            model=response.model,
            usage={
                "prompt": response.usage.prompt_tokens if response.usage else 0,
                "completion": response.usage.completion_tokens if response.usage else 0,
                "total": response.usage.total_tokens if response.usage else 0,
            },
            finish_reason=choice.finish_reason or "stop",
            reasoning=reasoning,
            raw=response,
        )
