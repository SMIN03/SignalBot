from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from signalbot.metal_api import MetalsSource, fetch_metals_history, fetch_metals_rates


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_source(path: Path) -> MetalsSource:
    payload = json.loads(path.read_text(encoding="utf-8"))
    access_key = os.getenv(payload.get("access_key_env", ""))
    history = payload.get("history", {})
    return MetalsSource(
        base_url=payload["base_url"],
        access_key=access_key,
        symbols=payload.get("symbols", ["XAU", "XAG"]),
        base=payload.get("base", "USD"),
        json_path=payload.get("json_path", "rates"),
        history_url=history.get("base_url"),
        history_json_path=history.get("json_path", "rates"),
    )


def _load_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_cache(path: Path, cache: dict) -> None:
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot metals fetch: pull gold/silver rates and build snapshot."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Path to a JSON file describing Metals-API source.",
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path("metals_cache.json"),
        help="Cache path for price history (default: metals_cache.json).",
    )
    parser.add_argument(
        "--max-points",
        type=int,
        default=200,
        help="Max points to keep per symbol (default: 200).",
    )
    parser.add_argument(
        "--seed-history",
        action="store_true",
        help="Seed history from a timeseries endpoint when cache is empty.",
    )
    parser.add_argument(
        "--history-start",
        type=str,
        default=None,
        help="Override history start date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--history-end",
        type=str,
        default=None,
        help="Override history end date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("metals_snapshot.json"),
        help="Output snapshot path (default: metals_snapshot.json).",
    )
    args = parser.parse_args()

    source = _load_source(args.source)
    cache = _load_cache(args.cache)
    if (args.seed_history or not cache) and source.history_url:
        config = json.loads(args.source.read_text(encoding="utf-8"))
        history_cfg = config.get("history", {})
        start_date = args.history_start or history_cfg.get("start_date")
        end_date = args.history_end or history_cfg.get("end_date")
        if start_date and end_date:
            history = fetch_metals_history(source, start_date, end_date)
            for symbol, prices in history.items():
                cache[symbol] = prices[-args.max_points :]
    rates = fetch_metals_rates(source)

    assets = []
    for symbol, price in rates.items():
        history = cache.get(symbol, [])
        history.append(price)
        history = history[-args.max_points :]
        cache[symbol] = history
        assets.append(
            {
                "symbol": symbol,
                "asset_type": "metals",
                "horizon": "بلند مدت",
                "prices": history,
            }
        )

    snapshot = {
        "portfolio_name": "Metals Portfolio",
        "generated_at": _now_iso(),
        "assets": assets,
    }
    _save_cache(args.cache, cache)
    args.output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
