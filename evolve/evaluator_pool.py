"""
自动评测池。

对求解器代码进行编译检查 → 沙箱执行 → 验证 → 评估的完整评测流程。
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from autosolver.evaluator import evaluate
from autosolver.models import Solution
from autosolver.parser import parse_instance
from autosolver.validator import validate
from evolve.sandbox import compile_check, run_solver_in_sandbox


def _solution_from_dict(data: dict) -> Solution:
    """将求解器返回的 dict 转为 Solution 模型。"""
    assignments: dict[str, list[str]] = {}
    for item in data.get("assignments", []):
        assignments[item["order_id"]] = list(item["rider_ids"])
    return Solution(assignments=assignments)


def evaluate_solver_code(
    solver_code: str,
    case_path: str | Path,
    time_limit: float = 5.0,
    sandbox_timeout: float = 15.0,
    max_output_bytes: int = 102400,
) -> dict[str, Any]:
    """对一段求解器代码在单个用例上做完整评测。

    流程: 编译检查 → 沙箱执行 → 验证 → 评估

    Args:
        solver_code: 求解器 Python 源代码。
        case_path: JSON 用例文件路径。
        time_limit: 求解器时间限制。
        sandbox_timeout: 沙箱子进程超时。

    Returns:
        包含评测结果的字典:
        {
            "instance": str,
            "accepted_count": int,
            "total_score": float,
            "elapsed": float,
            "error": str | None,
            "validation_errors": [...]
        }
    """
    case_path = Path(case_path)

    # 1. 编译检查
    ok, error = compile_check(solver_code)
    if not ok:
        return {
            "instance": str(case_path),
            "accepted_count": -1,
            "total_score": float("inf"),
            "elapsed": 0.0,
            "error": f"编译错误: {error}",
            "validation_errors": [],
        }

    # 2. 加载用例
    with open(case_path, encoding="utf-8") as f:
        raw_instance: dict = json.load(f)
    instance = parse_instance(raw_instance)

    # 3. 沙箱执行
    t0 = time.monotonic()
    raw_solution, stdout, stderr = run_solver_in_sandbox(
        solver_code=solver_code,
        instance=raw_instance,
        time_limit=time_limit,
        timeout_seconds=sandbox_timeout,
        max_output_bytes=max_output_bytes,
    )
    elapsed = time.monotonic() - t0

    if raw_solution is None:
        err_msg = stderr.strip() or stdout.strip() or "未知运行时错误"
        return {
            "instance": str(case_path),
            "accepted_count": -1,
            "total_score": float("inf"),
            "elapsed": round(elapsed, 4),
            "error": err_msg[:500],
            "validation_errors": [],
        }

    # 4. 转换 Solution 模型
    try:
        solution = _solution_from_dict(raw_solution)
    except Exception as e:
        return {
            "instance": str(case_path),
            "accepted_count": -1,
            "total_score": float("inf"),
            "elapsed": round(elapsed, 4),
            "error": f"输出格式错误: {e}",
            "validation_errors": [],
        }

    # 5. 验证
    errors = validate(instance, solution)
    if errors:
        return {
            "instance": str(case_path),
            "accepted_count": -1,
            "total_score": float("inf"),
            "elapsed": round(elapsed, 4),
            "error": "验证失败",
            "validation_errors": errors,
        }

    # 6. 评估
    ev = evaluate(instance, solution)
    return {
        "instance": str(case_path),
        "accepted_count": ev.accepted_count,
        "total_score": ev.total_score,
        "elapsed": round(elapsed, 4),
        "error": None,
        "validation_errors": [],
    }


def evaluate_solver_code_batch(
    solver_code: str,
    cases_dir: str | Path,
    subsets: list[str] | None = None,
    time_limit: float = 5.0,
    sandbox_timeout: float = 15.0,
    max_output_bytes: int = 102400,
) -> list[dict[str, Any]]:
    """对一段求解器代码在批量用例上做评测。

    Args:
        solver_code: 求解器源代码。
        cases_dir: 评测用例根目录。
        subsets: 要使用的子目录列表，如 ["small", "medium"]。
        time_limit: 每个用例的求解时间限制。
        sandbox_timeout: 每个用例的沙箱超时。

    Returns:
        每个用例的评测结果列表。
    """
    cases_root = Path(cases_dir)
    if subsets is None:
        subsets = ["small", "medium"]

    case_files: list[Path] = []
    for subset in subsets:
        subset_dir = cases_root / subset
        if subset_dir.is_dir():
            case_files.extend(sorted(subset_dir.glob("*.json")))

    results: list[dict[str, Any]] = []
    for case_path in case_files:
        result = evaluate_solver_code(
            solver_code=solver_code,
            case_path=case_path,
            time_limit=time_limit,
            sandbox_timeout=sandbox_timeout,
            max_output_bytes=max_output_bytes,
        )
        results.append(result)

    return results


def aggregate_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总批量评测结果。

    Returns:
        {
            "total_accepted": int,
            "total_score": float,
            "cases_passed": int,
            "cases_failed": int,
            "errors": [...],
            "per_case": [...]
        }
    """
    total_accepted = 0
    total_score = 0.0
    passed = 0
    failed = 0
    errors: list[str] = []

    for r in results:
        if r["accepted_count"] >= 0:
            total_accepted += r["accepted_count"]
            total_score += r["total_score"]
            passed += 1
        else:
            failed += 1
            if r.get("error"):
                errors.append(f"{Path(r['instance']).name}: {r['error']}")

    return {
        "total_accepted": total_accepted,
        "total_score": total_score,
        "cases_passed": passed,
        "cases_failed": failed,
        "errors": errors,
        "per_case": results,
    }
