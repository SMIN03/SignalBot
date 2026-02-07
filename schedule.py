from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from signalbot import analyze_portfolio
from signalbot.backtest import backtest_portfolio
from signalbot.market import load_snapshot
from signalbot.news import summarize_news, NewsSource


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(payload: dict, output: Path | None) -> None:
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    if output:
        output.write_text(data, encoding="utf-8")
    else:
        print(data)


def _load_news_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_news_cache(path: Path, cache: dict) -> None:
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _append_news_history(
    cache: dict,
    source_name: str,
    summary: dict,
    max_points: int,
    timestamp: str,
) -> None:
    history = cache.get(source_name, [])
    history.append(
        {
            "timestamp": timestamp,
            "sentiment_score": summary.get("sentiment_score", 0),
            "sentiment_label": summary.get("sentiment_label", "neutral"),
            "headline_count": summary.get("headline_count", 0),
        }
    )
    cache[source_name] = history[-max_points:]


def _label_from_score(score: float) -> str:
    if score > 0:
        return "positive"
    if score < 0:
        return "negative"
    return "neutral"


def _trend_from_change(current: float | None, previous: float | None) -> str:
    if current is None or previous is None:
        return "unknown"
    if current > previous:
        return "up"
    if current < previous:
        return "down"
    return "flat"


def _build_news_context(cache: dict, summaries: list[dict]) -> dict:
    sources = []
    latest_scores = []
    previous_scores = []
    for summary in summaries:
        source_name = summary.get("source", "unknown")
        history = cache.get(source_name, [])
        scores = [entry.get("sentiment_score", 0) for entry in history]
        latest = scores[-1] if scores else summary.get("sentiment_score", 0)
        previous = scores[-2] if len(scores) >= 2 else None
        avg_score = mean(scores) if scores else latest
        sources.append(
            {
                "source": source_name,
                "history_points": len(scores),
                "average_score": avg_score,
                "latest_score": latest,
                "trend": _trend_from_change(latest, previous),
            }
        )
        latest_scores.append(latest)
        if previous is not None:
            previous_scores.append(previous)

    overall_score = mean(latest_scores) if latest_scores else 0.0
    overall_previous = mean(previous_scores) if previous_scores else None
    return {
        "overall_score": overall_score,
        "overall_label": _label_from_score(overall_score),
        "overall_trend": _trend_from_change(overall_score, overall_previous),
        "sources": sources,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot scheduler: run backtest then analyze on a schedule."
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to a JSON file containing asset observations.",
    )
    parser.add_argument(
        "--interval-hours",
        type=float,
        default=4.0,
        help="Hours between each analysis run (default: 4).",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=0,
        help="Number of runs (0 means run forever).",
    )
    parser.add_argument(
        "--backtest-first",
        action="store_true",
        help="Run a backtest before scheduled analysis.",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=5,
        help="Backtest lookback window (default: 5).",
    )
    parser.add_argument(
        "--forward-steps",
        type=int,
        default=3,
        help="Backtest forward steps (default: 3).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write analysis results.",
    )
    parser.add_argument(
        "--live-sources",
        type=Path,
        help="Optional live sources JSON to refresh snapshot before each run.",
    )
    parser.add_argument(
        "--live-cache",
        type=Path,
        default=Path("live_cache.json"),
        help="Path to cache price history for live sources.",
    )
    parser.add_argument(
        "--live-max-points",
        type=int,
        default=60,
        help="Max points to keep per live asset (default: 60).",
    )
    parser.add_argument(
        "--snapshot-output",
        type=Path,
        default=Path("live_snapshot.json"),
        help="Snapshot output path when live sources are used.",
    )
    parser.add_argument(
        "--news-sources",
        type=Path,
        help="Optional news sources JSON to attach sentiment summaries.",
    )
    parser.add_argument(
        "--news-limit",
        type=int,
        default=20,
        help="Max headlines per news source (default: 20).",
    )
    parser.add_argument(
        "--news-cache",
        type=Path,
        default=Path("news_cache.json"),
        help="Path to cache news sentiment history (default: news_cache.json).",
    )
    parser.add_argument(
        "--news-max-points",
        type=int,
        default=120,
        help="Max cached sentiment points per source (default: 120).",
    )
    args = parser.parse_args()
    snapshot = load_snapshot(args.input)

    if args.backtest_first:
        backtest_payload = {
            "portfolio_name": snapshot.portfolio_name,
            "generated_at": snapshot.generated_at or _now_iso(),
            "window": args.window,
            "forward_steps": args.forward_steps,
            **backtest_portfolio(
                snapshot.observations,
                window=args.window,
                forward_steps=args.forward_steps,
            ),
        }
        _emit(backtest_payload, args.output)

    interval_seconds = max(args.interval_hours, 0.1) * 3600
    iteration = 0
    while True:
        iteration += 1
        if args.live_sources:
            from live_fetch import _build_snapshot, _load_cache, _load_sources, _save_cache

            sources = _load_sources(args.live_sources)
            cache = _load_cache(args.live_cache)
            snapshot_payload = _build_snapshot(
                sources=sources,
                cache=cache,
                max_points=args.live_max_points,
                portfolio_name=snapshot.portfolio_name,
            )
            _save_cache(args.live_cache, cache)
            args.snapshot_output.write_text(
                json.dumps(snapshot_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            snapshot = load_snapshot(args.snapshot_output)
        else:
            snapshot = load_snapshot(args.input)
        results = analyze_portfolio(snapshot.observations)
        news_summary = None
        if args.news_sources:
            news_payload = json.loads(args.news_sources.read_text(encoding="utf-8"))
            sources = [
                NewsSource(
                    name=item["name"],
                    endpoint=item["endpoint"],
                    json_path=item["json_path"],
                    title_path=item["title_path"],
                )
                for item in news_payload.get("sources", [])
            ]
            news_summary = [
                summarize_news(source, limit=args.news_limit) for source in sources
            ]
            news_cache = _load_news_cache(args.news_cache)
            timestamp = snapshot.generated_at or _now_iso()
            for summary in news_summary:
                _append_news_history(
                    news_cache,
                    summary.get("source", "unknown"),
                    summary,
                    args.news_max_points,
                    timestamp,
                )
            _save_news_cache(args.news_cache, news_cache)
        analysis_payload = {
            "portfolio_name": snapshot.portfolio_name,
            "generated_at": snapshot.generated_at or _now_iso(),
            "results": [asdict(result) for result in results],
        }
        if news_summary is not None:
            analysis_payload["news_summary"] = news_summary
            analysis_payload["news_context"] = _build_news_context(
                news_cache, news_summary
            )
        _emit(analysis_payload, args.output)

        if args.iterations and iteration >= args.iterations:
            break
        time.sleep(interval_seconds)


if __name__ == "__main__":
    main()
