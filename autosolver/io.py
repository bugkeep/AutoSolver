from __future__ import annotations

import json
from typing import Any

from autosolver.models import EvaluationResult, Solution


def solution_to_dict(
    solution: Solution,
    evaluation: EvaluationResult | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "assignments": [
            {"order_id": order_id, "rider_ids": rider_ids}
            for order_id, rider_ids in sorted(solution.assignments.items())
        ]
    }

    if evaluation is not None:
        data["evaluation"] = {
            "accepted_count": evaluation.accepted_count,
            "total_score": evaluation.total_score,
        }

    return data


def solution_to_json(
    solution: Solution,
    evaluation: EvaluationResult | None = None,
) -> str:
    return json.dumps(solution_to_dict(solution, evaluation), ensure_ascii=False, indent=2)
