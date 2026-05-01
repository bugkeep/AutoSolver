"""
Order-scarcity greedy solver.

Assigns riders to orders sorted by available rider count (most constrained first),
then applies local replacement and swap improvements.

Strategy:
1. Sort orders by the number of available (order, rider) pairs (ascending — most constrained first)
2. For each order, assign the lowest-score available rider (single assignment)
3. Local search: try direct rider replacements and two-way swaps to reduce total score
"""

from __future__ import annotations

import time
import random
from collections import defaultdict, Counter


def solve(instance: dict, time_limit: float = 10.0) -> dict:
    deadline = time.monotonic() + time_limit - 0.1

    orders = instance["orders"]
    riders = instance["riders"]
    pair_scores = instance["pair_scores"]
    max_riders_per_order = instance.get("max_riders_per_order", 1)
    max_orders_per_rider = instance.get("max_orders_per_rider", 1)

    # Build adjacency structures
    order_pairs: dict[str, list[dict]] = defaultdict(list)
    pair_lookup: dict[tuple[str, str], float] = {}
    for p in pair_scores:
        oid = p["order_id"]
        rid = p["rider_id"]
        order_pairs[oid].append(p)
        pair_lookup[(oid, rid)] = p["score"]
    for oid in order_pairs:
        order_pairs[oid].sort(key=lambda x: x["score"])

    # Sort orders by available rider count (most constrained first)
    order_deg = {oid: len(lst) for oid, lst in order_pairs.items()}
    sorted_orders = sorted(orders, key=lambda o: order_deg.get(o["id"], 0))

    assigned_orders: dict[str, str] = {}          # order_id -> rider_id
    rider_orders: dict[str, list[str]] = defaultdict(list)

    # Initial greedy assignment
    for ord_obj in sorted_orders:
        oid = ord_obj["id"]
        if oid in assigned_orders:
            continue
        for p in order_pairs.get(oid, []):
            rid = p["rider_id"]
            if len(rider_orders.get(rid, [])) >= max_orders_per_rider:
                continue
            # Check if rider already assigned to another order (single assignment for simplicity)
            # This is valid: max_riders_per_order may be > 1, but single-assignment is always feasible
            # and usually better for minimizing total_score
            already_used = rid in assigned_orders.values()
            if already_used:
                continue
            assigned_orders[oid] = rid
            rider_orders[rid].append(oid)
            break

    def _get_score(oid: str, rid: str) -> float | None:
        return pair_lookup.get((oid, rid))

    # Local search: direct replacement and swap improvements
    rng = random.Random()
    improved = True
    while time.monotonic() < deadline and improved:
        improved = False

        # Try direct replacement: for each order, try a lower-score rider
        for oid, current_rid in list(assigned_orders.items()):
            current_score = _get_score(oid, current_rid)
            if current_score is None:
                continue
            for p in order_pairs.get(oid, []):
                if p["score"] >= current_score:
                    break  # sorted by score asc, no better option left
                new_rid = p["rider_id"]
                if len(rider_orders.get(new_rid, [])) >= max_orders_per_rider:
                    continue
                if new_rid in assigned_orders.values():
                    continue
                # Execute replacement
                del assigned_orders[oid]
                rider_orders[current_rid].remove(oid)
                assigned_orders[oid] = new_rid
                rider_orders[new_rid].append(oid)
                improved = True
                break
            if improved:
                break

        if improved:
            continue

        # Try two-way swap between orders
        order_ids = list(assigned_orders.keys())
        if len(order_ids) < 2:
            break
        for _ in range(min(20, len(order_ids) * len(order_ids))):
            if time.monotonic() >= deadline:
                break
            o1, o2 = rng.sample(order_ids, 2)
            r1 = assigned_orders.get(o1)
            r2 = assigned_orders.get(o2)
            if r1 is None or r2 is None or r1 == r2:
                continue
            s1_old = _get_score(o1, r1)
            s2_old = _get_score(o2, r2)
            s1_new = _get_score(o1, r2)
            s2_new = _get_score(o2, r1)
            if s1_new is None or s2_new is None:
                continue
            if s1_new + s2_new < s1_old + s2_old:
                assigned_orders[o1] = r2
                assigned_orders[o2] = r1
                rider_orders[r1].remove(o1)
                rider_orders[r2].remove(o2)
                rider_orders[r1].append(o2)
                rider_orders[r2].append(o1)
                improved = True
                break

    # Build output
    result: list[dict] = []
    for oid, rid in assigned_orders.items():
        result.append({"order_id": oid, "rider_ids": [rid]})
    result.sort(key=lambda x: x["order_id"])
    return {"assignments": result}
