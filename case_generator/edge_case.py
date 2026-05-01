"""
边界用例生成器。

生成各种边界情况的问题实例：
- 空实例（无订单/无骑手）
- 完全连接图
- 稀疏连接图
- 容量不均衡
- 大分数方差
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def empty_instance() -> dict[str, Any]:
    """空实例——无订单、无骑手。"""
    return {
        "orders": [],
        "riders": [],
        "pair_scores": [],
        "max_riders_per_order": 1,
        "max_orders_per_rider": 1,
    }


def fully_connected(
    num_orders: int = 5,
    num_riders: int = 3,
    max_riders_per_order: int = 1,
    max_orders_per_rider: int = 2,
) -> dict[str, Any]:
    """完全连接图——每个订单-骑手对都有分数。"""
    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]
    pair_scores = []
    score = 1.0
    for order in orders:
        for rider in riders:
            pair_scores.append({
                "order_id": order["id"],
                "rider_id": rider["id"],
                "score": score,
                "accept_prob": 0.9,
            })
            score += 1.0

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": max_riders_per_order,
        "max_orders_per_rider": max_orders_per_rider,
    }


def sparse_graph(
    num_orders: int = 10,
    num_riders: int = 5,
    max_riders_per_order: int = 1,
    max_orders_per_rider: int = 2,
) -> dict[str, Any]:
    """稀疏连接图——每个订单只有 1-2 个可用骑手。"""
    import random
    random.seed(42)

    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]
    pair_scores = []
    for order in orders:
        # 每个订单随机选 1-2 个骑手
        available = random.sample(riders, k=random.randint(1, min(2, num_riders)))
        for rider in available:
            pair_scores.append({
                "order_id": order["id"],
                "rider_id": rider["id"],
                "score": round(random.uniform(1.0, 10.0), 1),
                "accept_prob": round(random.uniform(0.3, 1.0), 2),
            })

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": max_riders_per_order,
        "max_orders_per_rider": max_orders_per_rider,
    }


def unbalanced_capacity(
    num_orders: int = 8,
    num_riders: int = 4,
) -> dict[str, Any]:
    """容量不均衡——某些订单可分配很多骑手，某些骑手可接很多订单。"""
    import random
    random.seed(42)

    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]
    pair_scores = []
    for order in orders:
        for rider in riders:
            if random.random() < 0.6:
                pair_scores.append({
                    "order_id": order["id"],
                    "rider_id": rider["id"],
                    "score": round(random.uniform(1.0, 10.0), 1),
                    "accept_prob": round(random.uniform(0.3, 1.0), 2),
                })

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": 3,
        "max_orders_per_rider": 4,
    }


def high_score_variance(
    num_orders: int = 6,
    num_riders: int = 4,
) -> dict[str, Any]:
    """大分数方差——分数差异极大，考验排序策略。"""
    import random
    random.seed(42)

    orders = [{"id": f"o{i + 1}"} for i in range(num_orders)]
    riders = [{"id": f"r{i + 1}"} for i in range(num_riders)]
    pair_scores = []
    for order in orders:
        for rider in riders:
            # 大部分分数很低，少数分数极高
            if random.random() < 0.3:
                score = random.uniform(50.0, 100.0)
            else:
                score = random.uniform(0.1, 3.0)
            pair_scores.append({
                "order_id": order["id"],
                "rider_id": rider["id"],
                "score": round(score, 1),
                "accept_prob": round(random.uniform(0.3, 1.0), 2),
            })

    return {
        "orders": orders,
        "riders": riders,
        "pair_scores": pair_scores,
        "max_riders_per_order": 1,
        "max_orders_per_rider": 2,
    }
