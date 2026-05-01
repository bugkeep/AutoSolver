"""
预算控制。

跟踪和限制时间/资源消耗，确保演化流程不会无限运行。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class Budget:
    """时间与资源预算追踪器。"""

    total_seconds: float                          # 总时间预算
    per_case_seconds: float = 5.0                 # 每用例时间限制
    per_generation_seconds: float = 0.0           # 每代预算（0 = 自动分配）
    max_generations: int = 10                     # 最大代数
    max_llm_calls: int = 50                       # 最大 LLM 调用次数

    # 运行时状态
    _start_time: float = field(default_factory=time.monotonic)
    _generation_start: float = 0.0
    _llm_call_count: int = 0
    _total_compile_errors: int = 0

    def elapsed(self) -> float:
        """已用时间（秒）。"""
        return time.monotonic() - self._start_time

    def remaining(self) -> float:
        """剩余时间（秒）。"""
        return max(0.0, self.total_seconds - self.elapsed())

    def is_exhausted(self) -> bool:
        """预算是否耗尽。"""
        return self.remaining() <= 0 or self._llm_call_count >= self.max_llm_calls

    def record_llm_call(self) -> None:
        """记录一次 LLM 调用。"""
        self._llm_call_count += 1

    def record_compile_error(self) -> None:
        """记录一次编译错误。"""
        self._total_compile_errors += 1

    def case_time_limit(self) -> float:
        """返回单用例求解时间限制，不超过剩余预算。"""
        return min(self.per_case_seconds, self.remaining())

    def status(self) -> dict:
        """返回预算状态摘要。"""
        return {
            "elapsed": round(self.elapsed(), 1),
            "remaining": round(self.remaining(), 1),
            "total": self.total_seconds,
            "llm_calls": self._llm_call_count,
            "max_llm_calls": self.max_llm_calls,
            "compile_errors": self._total_compile_errors,
            "exhausted": self.is_exhausted(),
        }
