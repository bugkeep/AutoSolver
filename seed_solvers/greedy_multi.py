from __future__ import annotations

import time
from collections import Counter


def solve(instance: dict, time_limit: float = 10.0) -> dict:
    """Greedy solver with multi-assignment support.

    Sorts pairs by (score ascending, accept_prob descending) and greedily
    assigns, allowing multiple riders per order and multiple orders per rider
    up to the configured limits.

    When max_riders_per_order > 1, an order may receive multiple riders.
    When max_orders_per_rider > 1, a rider may take multiple orders.
    """
    deadline = time.monotonic() + time_limit

    max_riders_per_order = instance.get("max_riders_per_order", 1)
    max_orders_per_rider = instance.get("max_orders_per_rider", 1)

    assignments: dict[str, list[str]] = {order["id"]: [] for order in instance.get("orders", [])}
    rider_loads: Counter[str] = Counter()

    pairs = sorted(
        instance.get("pair_scores", []),
        key=lambda p: (p["score"], -p.get("accept_prob", 1.0), p["order_id"], p["rider_id"]),
    )

    for pair in pairs:
        if time.monotonic() >= deadline:
            break

        order_id = pair["order_id"]
        rider_id = pair["rider_id"]
        order_riders = assignments[order_id]

        if len(order_riders) >= max_riders_per_order:
            continue
        if rider_id in order_riders:
            continue
        if rider_loads[rider_id] >= max_orders_per_rider:
            continue

        order_riders.append(rider_id)
        rider_loads[rider_id] += 1

    return {
        "assignments": [
            {"order_id": oid, "rider_ids": rids}
            for oid, rids in sorted(assignments.items())
            if rids
        ]
    }
