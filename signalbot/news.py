from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class NewsSource:
    name: str
    endpoint: str
    json_path: str
    title_path: str


POSITIVE_TERMS = {
    "gain",
    "growth",
    "surge",
    "rally",
    "beat",
    "strong",
    "positive",
    "record",
    "improve",
    "upside",
    "increase",
    "jump",
}

NEGATIVE_TERMS = {
    "drop",
    "fall",
    "decline",
    "risk",
    "weak",
    "negative",
    "loss",
    "downside",
    "warning",
    "concern",
    "selloff",
    "plunge",
}


def _read_json(url: str) -> dict:
    if url.startswith("file://"):
        payload = Path(url[7:]).read_text(encoding="utf-8")
        return json.loads(payload)
    request = Request(url, headers={"User-Agent": "SignalBot/1.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def _extract_path(payload: object, path: str) -> object:
    current = payload
    for key in path.split("."):
        if isinstance(current, list):
            current = current[int(key)]
        else:
            current = current[key]
    return current


def _headline_sentiment(headline: str) -> int:
    tokens = {token.strip(".,!?:;()[]").lower() for token in headline.split()}
    score = 0
    score += len(tokens & POSITIVE_TERMS)
    score -= len(tokens & NEGATIVE_TERMS)
    return score


def summarize_news(source: NewsSource, limit: int = 20) -> dict:
    payload = _read_json(source.endpoint)
    items = _extract_path(payload, source.json_path)
    headlines = []
    for item in list(items)[:limit]:
        headline = _extract_path(item, source.title_path)
        if headline:
            headlines.append(str(headline))

    if not headlines:
        return {
            "source": source.name,
            "headline_count": 0,
            "sentiment_score": 0,
            "sentiment_label": "neutral",
        }

    scores = [_headline_sentiment(headline) for headline in headlines]
    sentiment_score = sum(scores)
    if sentiment_score > 0:
        label = "positive"
    elif sentiment_score < 0:
        label = "negative"
    else:
        label = "neutral"

    return {
        "source": source.name,
        "headline_count": len(headlines),
        "sentiment_score": sentiment_score,
        "sentiment_label": label,
        "sample_headlines": headlines[:5],
    }
