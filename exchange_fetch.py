from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from signalbot.exchange_api import ExchangeKlineSource, fetch_exchange_closes


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_sources(path: Path) -> list[ExchangeKlineSource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for item in payload.get("sources", []):
        intervals = item.get("intervals", [])
        for interval in intervals:
            api_key = os.getenv(item.get("api_key_env", ""))
            api_secret = os.getenv(item.get("api_secret_env", ""))
            sources.append(
                ExchangeKlineSource(
                    name=item.get("name", "exchange"),
                    base_url=item["base_url"],
                    endpoint=item["endpoint"],
                    symbol=item["symbol"],
                    interval=interval,
                    limit=item.get("limit", 200),
                    api_key=api_key,
                    api_secret=api_secret,
                    api_key_header=item.get("api_key_header", "X-API-KEY"),
                    json_path=item.get("json_path", ""),
                    close_index=item.get("close_index", 4),
                )
            )
    return sources


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot exchange fetch: pull klines from authenticated exchanges."
    )
    parser.add_argument(
        "--sources",
        type=Path,
        required=True,
        help="Path to a JSON file describing exchange sources.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("exchange_snapshot.json"),
        help="Output snapshot JSON path (default: exchange_snapshot.json).",
    )
    parser.add_argument(
        "--portfolio-name",
        type=str,
        default="Exchange Portfolio",
        help="Portfolio name to embed in the snapshot.",
    )
    args = parser.parse_args()

    sources = _load_sources(args.sources)
    assets = []
    for source in sources:
        closes = fetch_exchange_closes(source)
        assets.append(
            {
                "symbol": f"{source.symbol}-{source.interval}",
                "asset_type": closes["asset_type"],
                "horizon": closes["horizon"],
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
