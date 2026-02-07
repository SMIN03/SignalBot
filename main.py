from __future__ import annotations

import argparse
from pathlib import Path

import json

from signalbot import analyze_portfolio
from signalbot.market import load_snapshot


def _to_dict(result):
    return {
        "symbol": result.symbol,
        "asset_type": result.asset_type,
        "horizon": result.horizon,
        "trend": result.trend,
        "change_percent": result.change_percent,
        "volatility_percent": result.volatility_percent,
        "risk_level": result.risk_level,
        "signal": result.signal,
        "signal_reason": result.signal_reason,
        "basis": result.basis,
        "confidence": result.confidence,
        "filters": result.filters,
        "entry_price": result.entry_price,
        "stop_loss": result.stop_loss,
        "take_profits": result.take_profits,
        "leverage": result.leverage,
        "risk_percent": result.risk_percent,
        "exit_note": result.exit_note,
        "summary": result.summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot: multi-asset analysis for crypto, gold, stocks, and oil.")
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to a JSON file containing asset observations.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write JSON analysis results.",
    )
    args = parser.parse_args()

    snapshot = load_snapshot(args.input)
    results = analyze_portfolio(snapshot.observations)
    output_payload = {
        "portfolio_name": snapshot.portfolio_name,
        "generated_at": snapshot.generated_at,
        "results": [_to_dict(result) for result in results],
    }

    if args.output:
        args.output.write_text(
            json.dumps(output_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        print(json.dumps(output_payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
