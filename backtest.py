from __future__ import annotations

import argparse
import json
from pathlib import Path

from signalbot.backtest import backtest_portfolio
from signalbot.market import load_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot backtest: rule-based signal evaluation.")
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to a JSON file containing asset price series.",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=5,
        help="Lookback window length for each signal (default: 5).",
    )
    parser.add_argument(
        "--forward-steps",
        type=int,
        default=3,
        help="Future steps used to score each signal (default: 3).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write JSON backtest results.",
    )
    args = parser.parse_args()

    snapshot = load_snapshot(args.input)
    results = backtest_portfolio(
        snapshot.observations,
        window=args.window,
        forward_steps=args.forward_steps,
    )
    output_payload = {
        "portfolio_name": snapshot.portfolio_name,
        "generated_at": snapshot.generated_at,
        "window": args.window,
        "forward_steps": args.forward_steps,
        **results,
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
