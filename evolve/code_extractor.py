"""
代码提取器。

从 LLM 响应中提取纯 Python 代码，处理以下情况：
- 纯 Python 代码
- ```python ... ``` Markdown 代码块
- ``` ... ``` 无语言标记的代码块
- <solver_code>...</solver_code> 标签
- 带解释文字的 def solve 代码
- 思考/推理内容与答案混在一起
- 截断输出（finish_reason=length / 括号不完整）
- 空输出或无 def solve
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field


class ErrorType:
    OK = "OK"
    EMPTY_OUTPUT = "EMPTY_OUTPUT"
    NO_CODE = "NO_CODE"
    NO_SOLVE = "NO_SOLVE"
    TRUNCATED = "TRUNCATED"
    COMPILE_ERROR = "COMPILE_ERROR"


@dataclass
class CodeExtractionResult:
    """代码提取结果。"""
    code: str = ""
    ok: bool = False
    error_type: str = ErrorType.NO_CODE
    reason: str = ""
    truncated: bool = False


def extract_solver_code(
    text: str,
    finish_reason: str = "stop",
) -> CodeExtractionResult:
    """从 LLM 响应中提取求解器代码。

    按优先级依次尝试多种提取策略。

    Args:
        text: LLM 返回的原始文本。
        finish_reason: API 返回的 finish_reason（用于截断检测）。

    Returns:
        CodeExtractionResult 实例。
    """
    if not text or not text.strip():
        return CodeExtractionResult(
            error_type=ErrorType.EMPTY_OUTPUT,
            reason="LLM 返回空内容",
        )

    code: str = ""
    method: str = ""

    # 1. <solver_code>...</solver_code>
    match = re.search(r"<solver_code>\s*\n?(.*?)</solver_code>", text, re.DOTALL)
    if match:
        code = match.group(1).strip()
        method = "solver_code 标签"

    # 2. ```python ... ```
    if not code:
        match = re.search(r"```python\s*\n(.*?)```", text, re.DOTALL)
        if match:
            code = match.group(1).strip()
            method = "```python 代码块"

    # 3. ``` ... ``` 中包含 def solve
    if not code:
        for match in re.finditer(r"```\s*\n(.*?)```", text, re.DOTALL):
            candidate = match.group(1).strip()
            if "def solve" in candidate:
                code = candidate
                method = "``` 代码块 (含 def solve)"
                break

    # 4. 从 def solve 定位起点，截取到文本末尾
    if not code:
        func_match = re.search(r"\bdef solve\s*\(.*?\)\s*(?:->.*?)?\s*:", text)
        if func_match:
            code = text[func_match.start():]
            # 如果后面有 ```，截断在最后一个 ``` 之前
            last_fence = code.rfind("```")
            if last_fence > 0:
                code = code[:last_fence].strip()
            method = "def solve 定位截取"

    if not code:
        return CodeExtractionResult(
            error_type=ErrorType.NO_CODE,
            reason="无法从 LLM 输出中定位代码（无代码块、无 def solve）",
        )

    # 清理：去掉开头结尾的空行和常见后缀说明文字
    code = _clean_extracted_code(code)

    # 基本检查
    if "def solve" not in code:
        return CodeExtractionResult(
            code=code,
            error_type=ErrorType.NO_SOLVE,
            reason=f"提取结果（{method}）不包含 def solve 函数定义",
        )

    # 截断判断
    truncated = _detect_truncation(code, finish_reason)

    # 编译检查
    compile_ok, compile_err = _compile_check(code)
    if not compile_ok:
        if truncated:
            return CodeExtractionResult(
                code=code,
                error_type=ErrorType.TRUNCATED,
                reason=f"代码被截断（finish={finish_reason}），编译失败: {compile_err}",
                truncated=True,
            )
        return CodeExtractionResult(
            code=code,
            error_type=ErrorType.COMPILE_ERROR,
            reason=f"编译失败: {compile_err}",
        )

    # AST 检查
    if not _has_solve_function(code):
        return CodeExtractionResult(
            code=code,
            error_type=ErrorType.NO_SOLVE,
            reason="代码编译通过但 AST 中未找到 solve 函数（可能是嵌套定义或非标准结构）",
        )

    # 参数检查
    if not _solve_has_required_params(code):
        return CodeExtractionResult(
            code=code,
            error_type=ErrorType.NO_SOLVE,
            reason="solve 函数缺少必需的 instance 和 time_limit 参数",
        )

    if truncated:
        return CodeExtractionResult(
            code=code,
            ok=True,
            error_type=ErrorType.OK,
            reason=f"代码可用但可能被截断（finish={finish_reason}）",
            truncated=True,
        )

    return CodeExtractionResult(
        code=code,
        ok=True,
        error_type=ErrorType.OK,
        reason=f"提取成功（{method}）",
    )


# ---------------------------------------------------------------------------
# 内部辅助函数
# ---------------------------------------------------------------------------

def _clean_extracted_code(code: str) -> str:
    """清理提取出的代码：去掉尾部非代码文字、多余空行。"""
    lines = code.split("\n")
    # 去掉尾部常见的尾部说明文字行
    while lines and (
        lines[-1].strip() == "```"
        or re.match(r"^(Here|This|The|以上|这段|上述|Now|Let|You|Note|Keep)", lines[-1].strip())
    ):
        lines.pop()
    return "\n".join(lines).strip()


def _detect_truncation(code: str, finish_reason: str) -> bool:
    """检测代码是否可能被截断。"""
    if finish_reason == "length":
        return True
    # 括号不匹配（简单启发式）
    brackets = {"(": ")", "[": "]", "{": "}"}
    stack: list[str] = []
    for ch in code:
        if ch in brackets:
            stack.append(brackets[ch])
        elif ch in brackets.values():
            if stack and stack[-1] == ch:
                stack.pop()
            elif not stack:
                return True  # 多了右括号——不太可能截断，但标记一下
    if stack:
        # 括号未闭合——检查是否在末尾
        return True
    # 检查是否以不完整的行结尾（如 "def solve(" 或 "    return {"）
    last_line = code.rstrip().split("\n")[-1].strip()
    if last_line.endswith(("(", "[", "{", ",", ":", "\\")):
        return True
    if re.search(r"(def |class |return |import |from |for |while |if |else|elif|with |try |except )\s*$", last_line):
        return True
    return False


def _compile_check(code: str) -> tuple[bool, str]:
    """Python compile 检查。"""
    try:
        compile(code, "<solver>", "exec")
        return True, ""
    except SyntaxError as e:
        return False, f"语法错误: {e}"
    except Exception as e:
        return False, f"编译异常: {e}"


def _has_solve_function(code: str) -> bool:
    """通过 AST 检查是否包含有效的 solve 函数定义。"""
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "solve":
                return True
        return False
    except SyntaxError:
        return False


def _solve_has_required_params(code: str) -> bool:
    """检查 solve 函数是否包含 instance 和 time_limit 参数。"""
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "solve":
                params = [arg.arg for arg in node.args.args]
                return "instance" in params and "time_limit" in params
        return False
    except SyntaxError:
        return False


# ---------------------------------------------------------------------------
# 向后兼容的简化接口
# ---------------------------------------------------------------------------

def extract_python_code(text: str) -> str:
    """向后兼容：从 LLM 响应中提取 Python 代码（返回字符串）。"""
    result = extract_solver_code(text)
    return result.code


def is_valid_solver_code(code: str) -> bool:
    """向后兼容：检查代码是否包含必需的 solve 函数定义（增强版）。"""
    if not code or "def solve" not in code:
        return False
    # 只检查到 AST 级别
    compile_ok, _ = _compile_check(code)
    if not compile_ok:
        return False
    return _has_solve_function(code) and _solve_has_required_params(code)
