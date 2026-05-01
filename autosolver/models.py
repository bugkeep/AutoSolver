from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Order:
    id: str


@dataclass(frozen=True)
class Rider:
    id: str


@dataclass(frozen=True)
class PairScore:
    order_id: str
    rider_id: str
    score: float
    accept_prob: float = 1.0


@dataclass(frozen=True)
class Instance:
    orders: dict[str, Order]
    riders: dict[str, Rider]
    pair_scores: dict[tuple[str, str], PairScore]
    max_riders_per_order: int = 1
    max_orders_per_rider: int = 1

    def pair(self, order_id: str, rider_id: str) -> PairScore | None:
        return self.pair_scores.get((order_id, rider_id))


@dataclass
class Solution:
    assignments: dict[str, list[str]] = field(default_factory=dict)

    def assigned_order_count(self) -> int:
        return sum(1 for rider_ids in self.assignments.values() if rider_ids)


@dataclass(frozen=True)
class EvaluationResult:
    accepted_count: int
    total_score: float

    @property
    def objective(self) -> tuple[int, float]:
        return (-self.accepted_count, self.total_score)


def is_better(candidate: EvaluationResult, incumbent: EvaluationResult | None) -> bool:
    if incumbent is None:
        return True
    if candidate.accepted_count != incumbent.accepted_count:
        return candidate.accepted_count > incumbent.accepted_count
    return candidate.total_score < incumbent.total_score
