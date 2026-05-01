"""
LLM 客户端抽象基类。

所有 LLM 客户端必须实现 generate() 方法，返回统一的响应格式。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMResponse:
    """统一的 LLM 响应格式。"""
    content: str                          # 模型返回的纯文本内容（不含思考）
    model: str = ""                       # 实际使用的模型名
    usage: dict[str, int] = field(default_factory=dict)  # token 用量 {prompt, completion, total}
    finish_reason: str = "stop"           # stop, length, error
    reasoning: str = ""                   # 思考/推理内容（不与 content 混合）
    raw: Any = None                       # 原始响应对象（调试用）


class BaseLLMClient(ABC):
    """LLM 客户端抽象基类。

    子类需要实现 _call_api() 方法，处理具体的 API 调用逻辑。
    """

    def __init__(self, model: str = "", temperature: float = 0.7, max_tokens: int = 4096):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    @abstractmethod
    def _call_api(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """调用具体的 LLM API。"""
        ...

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """生成回复，包含异常处理。"""
        try:
            return self._call_api(system_prompt, user_prompt)
        except Exception as e:
            return LLMResponse(
                content="",
                model=self.model,
                finish_reason="error",
                raw=str(e),
            )
