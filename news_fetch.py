from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from signalbot.news import NewsSource, summarize_news


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_sources(path: Path) -> list[NewsSource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for item in payload.get("sources", []):
        sources.append(
            NewsSource(
                name=item["name"],
                endpoint=item["endpoint"],
                json_path=item["json_path"],
                title_path=item["title_path"],
            )
        )
    return sources


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot news fetch: summarize headlines sentiment."
    )
    parser.add_argument(
        "--sources",
        type=Path,
        required=True,
        help="Path to a JSON file describing news sources.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Max headlines per source (default: 20).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("news_summary.json"),
        help="Output summary JSON path (default: news_summary.json).",
    )
    args = parser.parse_args()

    sources = _load_sources(args.sources)
    summaries = [summarize_news(source, limit=args.limit) for source in sources]
    output = {
        "generated_at": _now_iso(),
        "summaries": summaries,
    }
    args.output.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
