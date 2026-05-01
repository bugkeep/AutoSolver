"""
产物管理器。

管理演化过程中产生的所有文件产物：
- 生成的求解器代码（generated_solvers/）
- LLM 提示词记录（results/prompts/）
- 日志文件（results/logs/）
- 策略笔记（results/strategy_notes.md）
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
PROMPTS_DIR = RESULTS_DIR / "prompts"
LOGS_DIR = RESULTS_DIR / "logs"
STRATEGY_NOTES = RESULTS_DIR / "strategy_notes.md"


def ensure_dirs() -> None:
    """确保所有产物目录存在。"""
    for d in [RESULTS_DIR, PROMPTS_DIR, LOGS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def save_prompt(generation: int, name: str, system_prompt: str, user_prompt: str) -> Path:
    """保存 LLM 提示词到 results/prompts/。

    Args:
        generation: 代数。
        name: 提示词用途名（如 "mutate", "repair_compile"）。
        system_prompt: 系统提示词。
        user_prompt: 用户提示词。

    Returns:
        保存的文件路径。
    """
    ensure_dirs()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"gen{generation:03d}_{name}_{ts}.json"
    path = PROMPTS_DIR / filename
    data = {
        "generation": generation,
        "name": name,
        "timestamp": datetime.now().isoformat(),
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def append_strategy_note(text: str) -> None:
    """在策略笔记中追加一条记录。"""
    ensure_dirs()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"\n## {ts}\n\n{text}\n"
    with open(STRATEGY_NOTES, "a", encoding="utf-8") as f:
        f.write(entry)


def write_log(generation: int, level: str, message: str) -> None:
    """写入日志文件。"""
    ensure_dirs()
    log_path = LOGS_DIR / f"generation_{generation:03d}.log"
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{level}] {message}\n"
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(line)


def list_solver_files() -> list[Path]:
    """列出所有求解器文件（种子 + 生成）。"""
    seed = sorted((ROOT / "seed_solvers").glob("*.py"))
    generated = sorted((ROOT / "generated_solvers").glob("solver_*.py"))
    return seed + generated
