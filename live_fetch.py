from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from signalbot.live import LiveSource, fetch_price


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_sources(path: Path) -> list[LiveSource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for item in payload.get("sources", []):
        sources.append(
            LiveSource(
                symbol=item["symbol"],
                asset_type=item.get("asset_type", "unknown"),
                horizon=item.get("horizon", "کوتاه مدت"),
                endpoint=item["endpoint"],
                json_path=item["json_path"],
            )
        )
    return sources


def _load_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_cache(path: Path, cache: dict) -> None:
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _build_snapshot(
    sources: list[LiveSource],
    cache: dict,
    max_points: int,
    portfolio_name: str,
) -> dict:
    assets = []
    for source in sources:
        price = fetch_price(source)
        history = cache.get(source.symbol, [])
        history.append(price)
        history = history[-max_points:]
        cache[source.symbol] = history
        assets.append(
            {
                "symbol": source.symbol,
                "asset_type": source.asset_type,
                "horizon": source.horizon,
                "prices": history,
            }
        )
    return {
        "portfolio_name": portfolio_name,
        "generated_at": _now_iso(),
        "assets": assets,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot live fetch: pull market prices and build snapshots."
    )
    parser.add_argument(
        "--sources",
        type=Path,
        required=True,
        help="Path to a JSON file describing live sources.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path("live_cache.json"),
        help="Path to cache price history (default: live_cache.json).",
    )
    parser.add_argument(
        "--max-points",
        type=int,
        default=60,
        help="Maximum number of price points to keep per asset.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("live_snapshot.json"),
        help="Output snapshot JSON path (default: live_snapshot.json).",
    )
    parser.add_argument(
        "--portfolio-name",
        type=str,
        default="Live Portfolio",
        help="Portfolio name to embed in the snapshot.",
    )
    args = parser.parse_args()

    sources = _load_sources(args.sources)
    cache = _load_cache(args.cache)
    snapshot = _build_snapshot(
        sources=sources,
        cache=cache,
        max_points=args.max_points,
        portfolio_name=args.portfolio_name,
    )
    _save_cache(args.cache, cache)
    args.output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
