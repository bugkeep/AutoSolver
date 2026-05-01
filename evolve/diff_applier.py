"""
代码应用器。

管理 generated_solvers/ 目录：
- 保存新生成的求解器代码
- 对已有求解器应用 diff 补丁
- 管理求解器文件的生命周期
"""

from __future__ import annotations

import re
from pathlib import Path

GENERATED_DIR = Path(__file__).resolve().parents[1] / "generated_solvers"


def _next_solver_id() -> int:
    """获取下一个可用的求解器编号。"""
    existing = sorted(GENERATED_DIR.glob("solver_*.py"))
    if not existing:
        return 1
    max_id = 0
    for p in existing:
        m = re.search(r"solver_(\d+)", p.stem)
        if m:
            max_id = max(max_id, int(m.group(1)))
    return max_id + 1


def save_solver(code: str, solver_id: int | None = None) -> Path:
    """将求解器代码保存到 generated_solvers/solver_NNNN.py。

    Args:
        code: 求解器 Python 源代码。
        solver_id: 指定编号，为 None 时自动分配。

    Returns:
        创建的文件路径。
    """
    if solver_id is None:
        solver_id = _next_solver_id()

    filename = f"solver_{solver_id:04d}.py"
    path = GENERATED_DIR / filename
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    return path


def apply_diff(solver_path: str | Path, diff_text: str) -> Path:
    """对已有求解器应用 unified diff，生成新求解器。

    解析 diff 文本，应用到源文件，保存为新文件。

    Args:
        solver_path: 源求解器文件路径。
        diff_text: unified diff 格式的补丁文本。

    Returns:
        新求解器文件路径。
    """
    src = Path(solver_path).read_text(encoding="utf-8")
    result_lines: list[str] = []
    src_lines = src.splitlines(keepends=True)
    line_idx = 0

    for diff_line in diff_text.splitlines():
        if diff_line.startswith("--- ") or diff_line.startswith("+++ "):
            continue
        if diff_line.startswith("@@ "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff_line)
            if m:
                old_start = int(m.group(1)) - 1  # 转为 0-indexed
                while line_idx < old_start and line_idx < len(src_lines):
                    result_lines.append(src_lines[line_idx])
                    line_idx += 1
            continue
        if diff_line.startswith(" "):
            # 上下文行——保持源码
            if line_idx < len(src_lines):
                result_lines.append(src_lines[line_idx])
                line_idx += 1
        elif diff_line.startswith("-"):
            # 删除行——跳过源码对应行
            if line_idx < len(src_lines):
                line_idx += 1
        elif diff_line.startswith("+"):
            # 新增行——写入结果
            result_lines.append(diff_line[1:] + "\n")

    # 追加剩余源码行
    while line_idx < len(src_lines):
        result_lines.append(src_lines[line_idx])
        line_idx += 1

    new_code = "".join(result_lines)
    return save_solver(new_code)


def list_generated() -> list[Path]:
    """返回所有已生成的求解器文件路径。"""
    return sorted(GENERATED_DIR.glob("solver_*.py"))


def read_solver(module_name: str) -> str:
    """读取求解器模块的源代码。

    Args:
        module_name: 如 "seed_solvers.greedy_single" 或 "generated_solvers.solver_0001"

    Returns:
        源代码字符串。
    """
    root = GENERATED_DIR.parent
    rel_path = module_name.replace(".", "/") + ".py"
    path = root / rel_path
    if not path.exists():
        raise FileNotFoundError(f"求解器文件不存在: {path}")
    return path.read_text(encoding="utf-8")
