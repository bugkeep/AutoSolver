from __future__ import annotations

from collections import Counter

from autosolver.models import Instance, Solution


def validate(instance: Instance, solution: Solution) -> list[str]:
    errors: list[str] = []
    rider_loads: Counter[str] = Counter()

    for order_id, rider_ids in solution.assignments.items():
        if order_id not in instance.orders:
            errors.append(f"Unknown order: {order_id}")
            continue

        if len(rider_ids) > instance.max_riders_per_order:
            errors.append(
                f"Order {order_id} has {len(rider_ids)} riders, "
                f"limit is {instance.max_riders_per_order}"
            )

        if len(rider_ids) != len(set(rider_ids)):
            errors.append(f"Order {order_id} has duplicate riders")

        for rider_id in rider_ids:
            if rider_id not in instance.riders:
                errors.append(f"Unknown rider: {rider_id}")
                continue
            if instance.pair(order_id, rider_id) is None:
                errors.append(f"Missing pair score for order {order_id}, rider {rider_id}")
                continue
            rider_loads[rider_id] += 1

    for rider_id, load in rider_loads.items():
        if load > instance.max_orders_per_rider:
            errors.append(
                f"Rider {rider_id} has {load} orders, "
                f"limit is {instance.max_orders_per_rider}"
            )

    return errors


def assert_valid(instance: Instance, solution: Solution) -> None:
    errors = validate(instance, solution)
    if errors:
        raise ValueError("; ".join(errors))
