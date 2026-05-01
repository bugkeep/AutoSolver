from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from autosolver.models import Instance, Order, PairScore, Rider


def load_instance(path: str | Path) -> Instance:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    return parse_instance(data)


def parse_instance(data: dict[str, Any]) -> Instance:
    orders = {item["id"]: Order(id=item["id"]) for item in data.get("orders", [])}
    riders = {item["id"]: Rider(id=item["id"]) for item in data.get("riders", [])}

    pair_scores: dict[tuple[str, str], PairScore] = {}
    for item in data.get("pair_scores", []):
        pair = PairScore(
            order_id=item["order_id"],
            rider_id=item["rider_id"],
            score=float(item["score"]),
            accept_prob=float(item.get("accept_prob", 1.0)),
        )
        pair_scores[(pair.order_id, pair.rider_id)] = pair

    return Instance(
        orders=orders,
        riders=riders,
        pair_scores=pair_scores,
        max_riders_per_order=int(data.get("max_riders_per_order", 1)),
        max_orders_per_rider=int(data.get("max_orders_per_rider", 1)),
    )
