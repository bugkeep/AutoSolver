"""
大规模用例生成器。

生成万级骑手/订单的评测用例，用于测试求解器在数据量大的场景下
能否自动选择合适的算法（如稀疏矩阵、近似算法等）。
"""

from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any


def generate_large(
    num_orders: int = 5000,
    num_riders: int = 10000,
    pair_density: float = 0.002,
    score_range: tuple[float, float] = (1.0, 100.0),
    max_riders_per_order: int = 2,
    max_orders_per_rider: int = 3,
    seed: int | None = 42,
) -> dict[str, Any]:
    """生成大规模问题实例。

    对于 10000 骑手 × 5000 订单 × 0.002 密度 ≈ 100K pair_scores，
    JSON 文件约 8-12 MB，适合压力测试。

    Args:
        num_orders: 订单数量。
        num_riders: 骑手数量。
        pair_density: pair_score 密度。
        max_riders_per_order: 每订单最大骑手数。
        max_orders_per_rider: 每骑手最大订单数。
        seed: 随机种子。
    """
    if seed is not None:
        random.seed(seed)

    t0 = time.monotonic()

    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]

    # 用采样而非全量遍历生成 pair_scores
    total_pairs = num_orders * num_riders
    target_pairs = int(total_pairs * pair_density)

    pair_scores: list[dict[str, Any]] = []
    # 使用 hash-based 采样避免构建全部组合
    seen: set[tuple[int, int]] = set()

    while len(pair_scores) < target_pairs:
        oi = random.randrange(num_orders)
        ri = random.randrange(num_riders)
        key = (oi, ri)
        if key in seen:
            continue
        seen.add(key)
        pair_scores.append({
            "order_id": orders[oi]["id"],
            "rider_id": riders[ri]["id"],
            "score": round(random.uniform(*score_range), 1),
            "accept_prob": round(random.uniform(0.1, 1.0), 2),
        })

    elapsed = time.monotonic() - t0
    print(f"  生成完成: {num_orders} 订单 × {num_riders} 骑手, "
          f"{len(pair_scores)} pairs, 耗时 {elapsed:.1f}s")

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": max_riders_per_order,
        "max_orders_per_rider": max_orders_per_rider,
    }


def generate_to_file(
    path: str | Path,
    num_orders: int = 5000,
    num_riders: int = 10000,
    pair_density: float = 0.002,
    max_riders_per_order: int = 2,
    max_orders_per_rider: int = 3,
    seed: int | None = 42,
) -> Path:
    """生成大规模用例并写入 JSON 文件。"""
    instance = generate_large(
        num_orders=num_orders,
        num_riders=num_riders,
        pair_density=pair_density,
        max_riders_per_order=max_riders_per_order,
        max_orders_per_rider=max_orders_per_rider,
        seed=seed,
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(instance, f, ensure_ascii=False)
    elapsed = time.monotonic() - t0
    size_mb = path.stat().st_size / (1024 * 1024)
    print(f"  写入: {path} ({size_mb:.1f} MB, {elapsed:.1f}s)")
    return path
