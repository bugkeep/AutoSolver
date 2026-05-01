"""
沙箱执行器。

在隔离的子进程中编译和运行求解器代码，捕获所有异常和输出。
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def run_solver_in_sandbox(
    solver_code: str,
    instance: dict[str, Any],
    time_limit: float = 5.0,
    timeout_seconds: float = 10.0,
    max_output_bytes: int = 10240,
) -> tuple[dict[str, Any] | None, str, str]:
    """在沙箱中执行求解器代码。

    将代码写入临时文件，通过子进程 import 并执行，
    返回求解结果或错误信息。

    Args:
        solver_code: 求解器 Python 源代码。
        instance: 问题实例字典。
        time_limit: 求解器时间限制（秒）。
        timeout_seconds: 子进程超时时间（秒）。
        max_output_bytes: 最大输出字节数。

    Returns:
        (solution_dict, stdout, stderr) 三元组。
        solution_dict 为 None 表示执行失败。
    """
    # 写入临时文件
    tmp_dir = tempfile.mkdtemp(prefix="autosolver_sandbox_")
    solver_path = Path(tmp_dir) / "solver.py"
    instance_path = Path(tmp_dir) / "instance.json"

    try:
        solver_path.write_text(solver_code, encoding="utf-8")
        instance_path.write_text(json.dumps(instance, ensure_ascii=False), encoding="utf-8")

        # 构造执行脚本
        runner_code = f"""
import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, r"{Path(__file__).resolve().parents[1]}")
sys.path.insert(0, r"{tmp_dir}")

try:
    from solver import solve
except Exception as e:
    print("IMPORT_ERROR:" + str(e), file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)

with open(r"{instance_path}", encoding="utf-8") as f:
    instance = json.load(f)

try:
    t0 = time.monotonic()
    solution = solve(instance, time_limit={time_limit})
    elapsed = time.monotonic() - t0
    print(json.dumps({{"solution": solution, "elapsed": elapsed}}, ensure_ascii=False))
except Exception as e:
    print("RUNTIME_ERROR:" + str(e), file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    sys.exit(2)
"""
        result = subprocess.run(
            [sys.executable, "-c", runner_code],
            capture_output=True,
            timeout=timeout_seconds,
            text=True,
        )

        stdout = result.stdout[:max_output_bytes]
        stderr = result.stderr[:max_output_bytes]

        if result.returncode != 0 or "IMPORT_ERROR" in stderr or "RUNTIME_ERROR" in stderr:
            return None, stdout, stderr

        # 解析输出
        try:
            output = json.loads(stdout.strip().split("\n")[-1])
            return output.get("solution"), stdout, stderr
        except json.JSONDecodeError:
            return None, stdout, stderr

    except subprocess.TimeoutExpired:
        return None, "", f"子进程超时（{timeout_seconds}秒）"
    except Exception as e:
        return None, "", str(e)
    finally:
        # 清理临时文件
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def compile_check(solver_code: str) -> tuple[bool, str]:
    """对求解器代码做静态语法检查。

    Returns:
        (是否通过, 错误信息) 元组。
    """
    try:
        compile(solver_code, "<solver>", "exec")
        return True, ""
    except SyntaxError as e:
        return False, f"语法错误: {e}"
    except Exception as e:
        return False, f"编译异常: {e}"
