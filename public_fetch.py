from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from signalbot.public_api import PublicKlineSource, fetch_binance_closes


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_sources(path: Path) -> list[PublicKlineSource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for item in payload.get("sources", []):
        intervals = item.get("intervals", [])
        for interval in intervals:
            sources.append(
                PublicKlineSource(
                    symbol=item["symbol"],
                    asset_type=item.get("asset_type", "crypto"),
                    horizon=item.get("horizon", "کوتاه مدت"),
                    interval=interval,
                    limit=item.get("limit", 200),
                )
            )
    return sources


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot public fetch: pull Binance klines for multiple intervals."
    )
    parser.add_argument(
        "--sources",
        type=Path,
        required=True,
        help="Path to a JSON file describing public sources.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("public_snapshot.json"),
        help="Output snapshot JSON path (default: public_snapshot.json).",
    )
    parser.add_argument(
        "--portfolio-name",
        type=str,
        default="Public Portfolio",
        help="Portfolio name to embed in the snapshot.",
    )
    args = parser.parse_args()

    sources = _load_sources(args.sources)
    assets = []
    for source in sources:
        closes = fetch_binance_closes(source)
        assets.append(
            {
                "symbol": f"{source.symbol}-{source.interval}",
                "asset_type": source.asset_type,
                "horizon": source.horizon,
                "prices": closes["prices"],
            }
        )

    snapshot = {
        "portfolio_name": args.portfolio_name,
        "generated_at": _now_iso(),
        "assets": assets,
    }
    args.output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
