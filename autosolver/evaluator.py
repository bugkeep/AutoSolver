from __future__ import annotations

from autosolver.models import EvaluationResult, Instance, Solution
from autosolver.validator import assert_valid


def evaluate(instance: Instance, solution: Solution) -> EvaluationResult:
    assert_valid(instance, solution)

    accepted_count = 0
    total_score = 0.0

    for order_id, rider_ids in solution.assignments.items():
        if not rider_ids:
            continue
        accepted_count += 1
        for rider_id in rider_ids:
            pair = instance.pair(order_id, rider_id)
            if pair is None:
                raise ValueError(f"Missing pair score for order {order_id}, rider {rider_id}")
            total_score += pair.score

    return EvaluationResult(accepted_count=accepted_count, total_score=total_score)
