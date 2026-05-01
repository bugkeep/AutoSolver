"""
Anthropic Claude API 客户端。

支持 Anthropic 官方 API 以及兼容端点（如 DeepSeek 的 /anthropic 端点）。
"""

from __future__ import annotations

import os

from evolve.llm_clients.base import BaseLLMClient, LLMResponse


class AnthropicClient(BaseLLMClient):
    """通过 Anthropic SDK 调用 Claude 系列模型（或兼容端点）。"""

    def __init__(
        self,
        model: str = "deepseek-v4-flash",
        temperature: float = 0.7,
        max_tokens: int = 4096,
        api_key: str | None = None,
        base_url: str = "",
    ):
        super().__init__(model=model, temperature=temperature, max_tokens=max_tokens)
        self.api_key = (api_key
                        or os.environ.get("ANTHROPIC_API_KEY", "")
                        or os.environ.get("ANTHROPIC_AUTH_TOKEN", ""))
        self.base_url = base_url or os.environ.get("ANTHROPIC_BASE_URL", "")

    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        import anthropic

        kwargs = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url

        client = anthropic.Anthropic(**kwargs)
        response = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )

        # 分离 text block 和 thinking block
        text_parts: list[str] = []
        thinking_parts: list[str] = []
        if response.content:
            for block in response.content:
                block_type = getattr(block, "type", "")
                if block_type == "text":
                    text_parts.append(getattr(block, "text", ""))
                elif block_type == "thinking":
                    thinking_parts.append(getattr(block, "thinking", ""))

        content = "\n".join(text_parts)
        reasoning = "\n".join(thinking_parts)
        usage = response.usage
        return LLMResponse(
            content=content,
            model=response.model,
            usage={
                "prompt": usage.input_tokens if usage else 0,
                "completion": usage.output_tokens if usage else 0,
                "total": (usage.input_tokens + usage.output_tokens) if usage else 0,
            },
            finish_reason=response.stop_reason or "stop",
            reasoning=reasoning,
            raw=response,
        )
