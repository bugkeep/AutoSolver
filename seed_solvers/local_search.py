from __future__ import annotations

import time
from collections import Counter


def solve(instance: dict, time_limit: float = 10.0) -> dict:
    """Local search solver.

    Starts from a greedy solution, then iteratively applies improving moves:
      - swap: exchange riders between two assigned orders
      - insert: add an unassigned pair when capacity allows
      - remove: drop a poorly-scored assignment

    Returns the best feasible solution found within the time limit.
    """
    deadline = time.monotonic() + time_limit * 0.95

    max_riders_per_order = instance.get("max_riders_per_order", 1)
    max_orders_per_rider = instance.get("max_orders_per_rider", 1)

    # Build score lookup: (order_id, rider_id) → score
    score_map: dict[tuple[str, str], float] = {}
    all_pairs: list[dict] = list(instance.get("pair_scores", []))
    for p in all_pairs:
        score_map[(p["order_id"], p["rider_id"])] = p["score"]

    order_ids = [o["id"] for o in instance.get("orders", [])]

    def _compute_objective(assignments: dict[str, list[str]]) -> tuple[int, float]:
        accepted = 0
        total = 0.0
        for oid in order_ids:
            rids = assignments.get(oid, [])
            if rids:
                accepted += 1
                for rid in rids:
                    total += score_map.get((oid, rid), 0.0)
        return accepted, total

    def _is_better(a_count: int, a_score: float, b_count: int, b_score: float) -> bool:
        if a_count != b_count:
            return a_count > b_count
        return a_score < b_score

    # Build initial solution via greedy
    assignments: dict[str, list[str]] = {oid: [] for oid in order_ids}
    rider_loads: Counter[str] = Counter()

    pairs_sorted = sorted(
        all_pairs,
        key=lambda p: (p["score"], -p.get("accept_prob", 1.0), p["order_id"], p["rider_id"]),
    )

    for pair in pairs_sorted:
        if time.monotonic() >= deadline:
            break
        oid = pair["order_id"]
        rid = pair["rider_id"]
        if len(assignments[oid]) >= max_riders_per_order:
            continue
        if rid in assignments[oid]:
            continue
        if rider_loads[rid] >= max_orders_per_rider:
            continue
        assignments[oid].append(rid)
        rider_loads[rid] += 1

    best_assignments = {oid: list(rids) for oid, rids in assignments.items()}
    best_count, best_score = _compute_objective(best_assignments)

    # Local search loop
    improved = True
    while improved and time.monotonic() < deadline:
        improved = False

        assigned_orders = [(oid, rids) for oid, rids in assignments.items() if rids]

        # --- Swap moves ---
        best_delta = None
        best_swap = None
        for i in range(len(assigned_orders)):
            oid_a, rids_a = assigned_orders[i]
            for ra in rids_a:
                for j in range(i + 1, len(assigned_orders)):
                    if time.monotonic() >= deadline:
                        break
                    oid_b, rids_b = assigned_orders[j]
                    for rb in rids_b:
                        if ra == rb:
                            continue
                        # Check: can ra go to order B? rb go to order A?
                        if ra in rids_b or rb in rids_a:
                            continue
                        if (oid_b, ra) not in score_map or (oid_a, rb) not in score_map:
                            continue
                        # Capacity for order B receiving ra: already checked ra not in rids_b,
                        # and len won't change (rb removed, ra added)
                        # Capacity for order A receiving rb: same logic
                        # Rider loads don't change for swap
                        old_score = (
                            score_map[(oid_a, ra)] + score_map[(oid_b, rb)]
                        )
                        new_score = (
                            score_map[(oid_a, rb)] + score_map[(oid_b, ra)]
                        )
                        delta_score = new_score - old_score
                        # accepted_count doesn't change: both orders remain non-empty
                        if delta_score < 0:
                            if best_delta is None or delta_score < best_delta:
                                best_delta = delta_score
                                best_swap = (oid_a, ra, oid_b, rb)

        if best_swap is not None:
            oid_a, ra, oid_b, rb = best_swap
            assignments[oid_a].remove(ra)
            assignments[oid_a].append(rb)
            assignments[oid_b].remove(rb)
            assignments[oid_b].append(ra)
            improved = True
            continue

        # --- Insert moves ---
        assigned_set: set[tuple[str, str]] = set()
        for oid, rids in assignments.items():
            for rid in rids:
                assigned_set.add((oid, rid))

        best_insert = None
        best_insert_delta = None
        for pair in pairs_sorted:
            if time.monotonic() >= deadline:
                break
            oid = pair["order_id"]
            rid = pair["rider_id"]
            if (oid, rid) in assigned_set:
                continue
            if rid in assignments[oid]:
                continue
            if len(assignments[oid]) >= max_riders_per_order:
                continue
            if rider_loads[rid] >= max_orders_per_rider:
                continue
            # Adding this pair
            was_empty = len(assignments[oid]) == 0
            delta_count = 1 if was_empty else 0
            delta_score = pair["score"]
            if delta_count > 0 or delta_score < 0:
                if best_insert_delta is None or delta_count > best_insert_delta[0] or (
                    delta_count == best_insert_delta[0] and delta_score < best_insert_delta[1]
                ):
                    best_insert_delta = (delta_count, delta_score)
                    best_insert = (oid, rid)

        if best_insert is not None:
            oid, rid = best_insert
            assignments[oid].append(rid)
            rider_loads[rid] += 1
            improved = True
            continue

        # --- Remove moves ---
        best_remove = None
        best_remove_delta = None
        for oid, rids in assigned_orders:
            for rid in rids:
                # Removing the last rider loses an accepted order
                would_be_empty = len(rids) == 1
                delta_count = -1 if would_be_empty else 0
                delta_score = -score_map[(oid, rid)]
                # A remove is only improving if it doesn't reduce accepted count
                # and reduces total score, OR if there's no better move
                if delta_count == 0 and delta_score < 0:
                    if best_remove_delta is None or delta_score < best_remove_delta:
                        best_remove_delta = delta_score
                        best_remove = (oid, rid)

        if best_remove is not None:
            oid, rid = best_remove
            assignments[oid].remove(rid)
            rider_loads[rid] -= 1
            improved = True
            continue

        # No improving move found — try a neutral swap to escape plateau
        if best_swap is None and best_insert is None and best_remove is None:
            best_neutral_swap = None
            for i in range(len(assigned_orders)):
                oid_a, rids_a = assigned_orders[i]
                for ra in rids_a:
                    for j in range(i + 1, len(assigned_orders)):
                        if time.monotonic() >= deadline:
                            break
                        oid_b, rids_b = assigned_orders[j]
                        for rb in rids_b:
                            if ra == rb:
                                continue
                            if ra in rids_b or rb in rids_a:
                                continue
                            if (oid_b, ra) not in score_map or (oid_a, rb) not in score_map:
                                continue
                            old_s = score_map[(oid_a, ra)] + score_map[(oid_b, rb)]
                            new_s = score_map[(oid_a, rb)] + score_map[(oid_b, ra)]
                            if new_s == old_s and best_neutral_swap is None:
                                best_neutral_swap = (oid_a, ra, oid_b, rb)
            if best_neutral_swap is not None:
                oid_a, ra, oid_b, rb = best_neutral_swap
                assignments[oid_a].remove(ra)
                assignments[oid_a].append(rb)
                assignments[oid_b].remove(rb)
                assignments[oid_b].append(ra)
                improved = True

        # Update best if current is better
        cur_count, cur_score = _compute_objective(assignments)
        if _is_better(cur_count, cur_score, best_count, best_score):
            best_count, best_score = cur_count, cur_score
            best_assignments = {oid: list(rids) for oid, rids in assignments.items()}

    return {
        "assignments": [
            {"order_id": oid, "rider_ids": rids}
            for oid, rids in sorted(best_assignments.items())
            if rids
        ]
    }
