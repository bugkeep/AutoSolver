"""
提示词构造器。

负责加载提示词模板、填充变量、选择合适的示例用例。
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from string import Template
from typing import Any

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def _load_template(name: str) -> str:
    """加载提示词模板文件。"""
    path = PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"提示词模板不存在: {path}")
    return path.read_text(encoding="utf-8")


def _sample_cases(cases_dir: str | Path, subsets: list[str], max_cases: int = 2) -> list[Path]:
    """从指定子集中随机采样评测用例。"""
    cases_root = Path(cases_dir)
    case_files: list[Path] = []
    for subset in subsets:
        subset_dir = cases_root / subset
        if subset_dir.is_dir():
            case_files.extend(sorted(subset_dir.glob("*.json")))
    if len(case_files) > max_cases:
        case_files = random.sample(case_files, max_cases)
    return case_files


def load_case(path: str | Path) -> str:
    """加载一个 JSON 用例文件，返回紧凑的 JSON 字符串。"""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return json.dumps(data, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------

def build_mutate_prompt(
    parent_code: str,
    accepted_count: int,
    total_score: float,
    passed: int,
    total_cases: int,
    example_case: str,
    failed_cases: str = "",
    *,
    compact: bool = False,
) -> str:
    """构造求解器变异提示词。

    Args:
        compact: True 时使用精简模板（适合本地小模型），False 用完整模板。
    """
    template_name = "mutate_solver_compact" if compact else "mutate_solver"
    template_str = _load_template(template_name)

    # 使用简单的模板替换（兼容 ```json 等 Mustache 不擅长的场景）
    prompt = template_str.replace("{{parent_code}}", parent_code)
    prompt = prompt.replace("{{accepted_count}}", str(accepted_count))
    prompt = prompt.replace("{{total_score}}", str(total_score))
    prompt = prompt.replace("{{passed}}", str(passed))
    prompt = prompt.replace("{{total_cases}}", str(total_cases))
    prompt = prompt.replace("{{example_case}}", example_case)
    prompt = prompt.replace("{{failed_cases}}", failed_cases)

    # 清理未使用的可选块
    import re
    prompt = re.sub(r'\{\{#failed_cases\}\}.*?\{\{/failed_cases\}\}', '', prompt, flags=re.DOTALL)

    return prompt


def build_repair_compile_prompt(
    solver_code: str,
    error_message: str,
    example_case: str,
) -> str:
    """构造编译错误修复提示词。"""
    template_str = _load_template("repair_compile_error")
    prompt = template_str.replace("{{solver_code}}", solver_code)
    prompt = prompt.replace("{{error_message}}", error_message)
    prompt = prompt.replace("{{example_case}}", example_case)
    return prompt


def build_repair_validation_prompt(
    solver_code: str,
    validation_errors: str,
    example_case: str,
) -> str:
    """构造验证错误修复提示词。"""
    template_str = _load_template("repair_validation_error")
    prompt = template_str.replace("{{solver_code}}", solver_code)
    prompt = prompt.replace("{{validation_errors}}", validation_errors)
    prompt = prompt.replace("{{example_case}}", example_case)
    return prompt


def build_reflection_prompt(
    best_solver_name: str,
    best_accepted: int,
    best_score: float,
    recent_runs: str,
    failure_stats: str,
) -> str:
    """构造反思提示词。"""
    template_str = _load_template("reflect_failures")
    prompt = template_str.replace("{{best_solver_name}}", best_solver_name)
    prompt = prompt.replace("{{best_accepted_count}}", str(best_accepted))
    prompt = prompt.replace("{{best_total_score}}", str(best_score))
    prompt = prompt.replace("{{recent_runs}}", recent_runs)
    prompt = prompt.replace("{{failure_stats}}", failure_stats)
    return prompt


def build_summarize_prompt(solvers: list[dict[str, Any]]) -> str:
    """构造求解器总结提示词。"""
    template_str = _load_template("summarize_best_solvers")
    solvers_block = ""
    for s in solvers:
        solvers_block += f"\n### {s['name']}\n"
        solvers_block += f"- 总分配订单数: {s.get('total_accepted', '?')}\n"
        solvers_block += f"- 总分数: {s.get('total_score', '?')}\n"
        solvers_block += f"```python\n{s.get('code', '')}\n```\n"
    prompt = template_str.replace("{{#solvers}}", "").replace("{{/solvers}}", "")
    prompt = prompt.replace("{{name}}", "").replace("{{code}}", "")
    prompt += "\n" + solvers_block
    return prompt
