"""
历史数据库。

管理实验记录（runs.jsonl）的读写，支持按求解器、用例等维度查询。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evolve.state import EvolutionState, SolverRecord


# 默认数据库路径
DEFAULT_PATH = Path(__file__).resolve().parents[1] / "results" / "runs.jsonl"


def _get_path(path: str | Path | None = None) -> Path:
    return Path(path) if path else DEFAULT_PATH


# ---------------------------------------------------------------------------
# 写入
# ---------------------------------------------------------------------------

def record_run(
    solver_name: str,
    instance_path: str,
    accepted_count: int,
    total_score: float,
    elapsed: float,
    *,
    generation: int = 0,
    path: str | Path | None = None,
) -> None:
    """追加一条运行记录到 JSONL 文件。"""
    filepath = _get_path(path)
    record: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "generation": generation,
        "solver": solver_name,
        "instance": str(instance_path),
        "accepted_count": accepted_count,
        "total_score": total_score,
        "elapsed": round(elapsed, 4),
    }
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def record_solver(solver: SolverRecord, *, path: str | Path | None = None) -> None:
    """将一个 SolverRecord 的每个用例结果写入数据库。"""
    for case_result in solver.per_case:
        record_run(
            solver_name=solver.name,
            instance_path=case_result.get("instance", ""),
            accepted_count=case_result.get("accepted_count", -1),
            total_score=case_result.get("total_score", float("inf")),
            elapsed=case_result.get("elapsed", 0.0),
            generation=solver.generation,
            path=path,
        )


def save_state(state: EvolutionState, *, path: str | Path | None = None) -> None:
    """保存演化状态摘要到 JSON 文件。"""
    filepath = _get_path(path).with_suffix(".state.json")
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(state.summary(), f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 读取
# ---------------------------------------------------------------------------

def load_runs(*, path: str | Path | None = None) -> list[dict[str, Any]]:
    """加载所有运行记录。"""
    filepath = _get_path(path)
    if not filepath.exists():
        return []
    runs: list[dict[str, Any]] = []
    with open(filepath, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                runs.append(json.loads(line))
    return runs


def best_run(*, path: str | Path | None = None) -> dict[str, Any] | None:
    """返回单条最优记录（按 accepted_count 降序, total_score 升序）。"""
    runs = load_runs(path=path)
    if not runs:
        return None
    return min(runs, key=lambda r: (-r["accepted_count"], r["total_score"]))


def runs_by_solver(solver_name: str, *, path: str | Path | None = None) -> list[dict[str, Any]]:
    """按求解器名称筛选记录。"""
    return [r for r in load_runs(path=path) if r["solver"] == solver_name]


def runs_by_generation(gen: int, *, path: str | Path | None = None) -> list[dict[str, Any]]:
    """按代数筛选记录。"""
    return [r for r in load_runs(path=path) if r.get("generation") == gen]


def solver_ranking(*, path: str | Path | None = None) -> list[dict[str, Any]]:
    """返回所有求解器的汇总排名（按总分排序）。"""
    from collections import defaultdict

    runs = load_runs(path=path)
    agg: dict[str, dict[str, Any]] = {}
    for r in runs:
        name = r["solver"]
        if name not in agg:
            agg[name] = {"solver": name, "total_accepted": 0, "total_score": 0.0, "cases": 0}
        if r["accepted_count"] >= 0:
            agg[name]["total_accepted"] += r["accepted_count"]
            agg[name]["total_score"] += r["total_score"]
            agg[name]["cases"] += 1

    ranking = list(agg.values())
    ranking.sort(key=lambda s: (-s["total_accepted"], s["total_score"]))
    return ranking
