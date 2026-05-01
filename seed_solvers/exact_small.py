"""
Exact oracle solver for small instances.

Uses DFS branch-and-bound to find the globally optimal solution
for instances with ≤8 orders and ≤12 riders. Falls back to a
greedy heuristic on larger instances.

This serves as a reference point: "how close is the evolved solver
to the true optimum on small cases?"
"""

from __future__ import annotations

import time
from collections import Counter
from itertools import combinations


# Thresholds for exact solving
MAX_ORDERS_EXACT = 8
MAX_RIDERS_EXACT = 12


def solve(instance: dict, time_limit: float = 10.0) -> dict:
    """Solve the order-rider assignment problem.

    Uses exact DFS branch-and-bound on small instances,
    falls back to greedy on larger ones.
    """
    orders = instance.get("orders", [])
    riders = instance.get("riders", [])

    if len(orders) <= MAX_ORDERS_EXACT and len(riders) <= MAX_RIDERS_EXACT:
        result = _exact_solve(instance, time_limit)
        if result is not None:
            return result
    return _greedy_solve(instance, time_limit)


def _exact_solve(instance: dict, time_limit: float) -> dict | None:
    """DFS branch-and-bound for global optimum. Returns None on timeout."""
    deadline = time.monotonic() + time_limit * 0.95

    orders = instance.get("orders", [])
    pair_scores = instance.get("pair_scores", [])
    max_riders_per_order = instance.get("max_riders_per_order", 1)
    max_orders_per_rider = instance.get("max_orders_per_rider", 1)

    score: dict[tuple[str, str], float] = {}
    valid_riders: dict[str, list[str]] = {}
    for p in pair_scores:
        oid, rid = p["order_id"], p["rider_id"]
        score[(oid, rid)] = p["score"]
        valid_riders.setdefault(oid, []).append(rid)

    order_ids = [o["id"] for o in orders]
    rider_ids = [r["id"] for r in instance.get("riders", [])]

    # Precompute all feasible rider subsets per order
    order_options: dict[str, list[tuple[tuple[str, ...], float]]] = {}
    for oid in order_ids:
        riders_for_order = valid_riders.get(oid, [])
        options: list[tuple[tuple[str, ...], float]] = [((), 0.0)]  # empty
        for k in range(1, max_riders_per_order + 1):
            for combo in combinations(riders_for_order, k):
                total_s = sum(score[(oid, rid)] for rid in combo)
                options.append((combo, total_s))
        # Sort by count desc then score asc for better pruning
        options.sort(key=lambda x: (-(1 if x[0] else 0), x[1]))
        order_options[oid] = options

    best = {"count": 0, "score": float("inf"), "assignment": {}}
    rider_load: dict[str, int] = {rid: 0 for rid in rider_ids}

    # Sort orders by fewest options (most constrained first)
    order_order = sorted(order_ids, key=lambda oid: len(order_options.get(oid, [])))

    def dfs(idx: int, current_count: int, current_score: float,
            current_assignments: dict[str, list[str]]) -> None:
        nonlocal best

        if time.monotonic() >= deadline:
            return

        if idx == len(order_order):
            if current_count > best["count"] or (
                current_count == best["count"] and current_score < best["score"]
            ):
                best = {
                    "count": current_count,
                    "score": current_score,
                    "assignment": {k: list(v) for k, v in current_assignments.items()},
                }
            return

        oid = order_order[idx]

        # Bound: remaining orders can at best all be accepted (count += remaining)
        remaining = len(order_order) - idx
        if current_count + remaining < best["count"]:
            return

        for riders_combo, option_score in order_options.get(oid, [((), 0.0)]):
            if time.monotonic() >= deadline:
                return

            # Check capacity
            ok = True
            for rid in riders_combo:
                if rider_load[rid] >= max_orders_per_rider:
                    ok = False
                    break
            if not ok:
                continue

            for rid in riders_combo:
                rider_load[rid] += 1

            new_count = current_count + (1 if riders_combo else 0)
            current_assignments[oid] = list(riders_combo)
            dfs(idx + 1, new_count, current_score + option_score, current_assignments)

            for rid in riders_combo:
                rider_load[rid] -= 1

    dfs(0, 0, 0.0, {})

    if time.monotonic() >= deadline:
        return None  # Timed out, caller should fall back

    return {
        "assignments": [
            {"order_id": oid, "rider_ids": rids}
            for oid, rids in sorted(best["assignment"].items())
            if rids
        ]
    }


def _greedy_solve(instance: dict, time_limit: float) -> dict:
    """Fallback greedy heuristic (same as greedy_single)."""
    deadline = time.monotonic() + time_limit * 0.95

    max_riders_per_order = instance.get("max_riders_per_order", 1)
    max_orders_per_rider = instance.get("max_orders_per_rider", 1)

    assignments: dict[str, list[str]] = {
        order["id"]: [] for order in instance.get("orders", [])
    }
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
