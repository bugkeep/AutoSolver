"""
随机用例生成器。

生成随机的问题实例，用于扩展评测集。
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any


def generate(
    num_orders: int = 10,
    num_riders: int = 5,
    pair_density: float = 0.7,
    score_range: tuple[float, float] = (1.0, 10.0),
    max_riders_per_order: int = 1,
    max_orders_per_rider: int = 2,
    seed: int | None = None,
) -> dict[str, Any]:
    """生成一个随机问题实例。

    Args:
        num_orders: 订单数量。
        num_riders: 骑手数量。
        pair_density: pair_score 的密度（0~1，表示多少比例的 (订单,骑手) 对有分数）。
        score_range: 分数的取值范围 (min, max)。
        max_riders_per_order: 每个订单最多分配的骑手数。
        max_orders_per_rider: 每个骑手最多分配的订单数。
        seed: 随机种子。

    Returns:
        符合输入格式的问题实例字典。
    """
    if seed is not None:
        random.seed(seed)

    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]

    pair_scores: list[dict[str, Any]] = []
    for order in orders:
        for rider in riders:
            if random.random() < pair_density:
                pair_scores.append({
                    "order_id": order["id"],
                    "rider_id": rider["id"],
                    "score": round(random.uniform(*score_range), 1),
                    "accept_prob": round(random.uniform(0.3, 1.0), 2),
                })

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": max_riders_per_order,
        "max_orders_per_rider": max_orders_per_rider,
    }


def generate_to_file(
    path: str | Path,
    num_orders: int = 10,
    num_riders: int = 5,
    pair_density: float = 0.7,
    max_riders_per_order: int = 1,
    max_orders_per_rider: int = 2,
    seed: int | None = None,
) -> Path:
    """生成随机用例并写入 JSON 文件。"""
    instance = generate(
        num_orders=num_orders,
        num_riders=num_riders,
        pair_density=pair_density,
        max_riders_per_order=max_riders_per_order,
        max_orders_per_rider=max_orders_per_rider,
        seed=seed,
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(instance, f, ensure_ascii=False, indent=2)
    return path
