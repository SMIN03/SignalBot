from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .analysis import AssetObservation


@dataclass(frozen=True)
class MarketSnapshot:
    portfolio_name: str
    generated_at: str
    observations: List[AssetObservation]


def load_snapshot(path: Path) -> MarketSnapshot:
    payload = json.loads(path.read_text(encoding="utf-8"))
    observations = []
    for item in payload.get("assets", []):
        observations.append(
            AssetObservation(
                symbol=item.get("symbol", "").strip(),
                asset_type=item.get("asset_type", "unknown").strip(),
                prices=item.get("prices", []),
                horizon=item.get("horizon", "کوتاه مدت"),
            )
        )
    return MarketSnapshot(
        portfolio_name=payload.get("portfolio_name", "بدون نام"),
        generated_at=payload.get("generated_at", ""),
        observations=observations,
    )
