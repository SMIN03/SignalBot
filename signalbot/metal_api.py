from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class MetalsSource:
    base_url: str
    access_key: str | None
    symbols: list[str]
    base: str = "USD"
    json_path: str = "rates"
    history_url: str | None = None
    history_json_path: str = "rates"


def _read_json(url: str) -> dict:
    if url.startswith("file://"):
        payload = Path(url[7:]).read_text(encoding="utf-8")
        return json.loads(payload)
    request = Request(url, headers={"User-Agent": "SignalBot/1.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def build_metals_url(source: MetalsSource) -> str:
    if source.base_url.startswith("file://"):
        return source.base_url
    params = {"symbols": ",".join(source.symbols), "base": source.base}
    if source.access_key:
        params["access_key"] = source.access_key
    query = urlencode(params)
    return f"{source.base_url}?{query}"


def build_metals_history_url(
    source: MetalsSource, start_date: str, end_date: str
) -> str:
    if not source.history_url:
        raise ValueError("history_url is required for timeseries fetches")
    if source.history_url.startswith("file://"):
        return source.history_url
    params = {
        "start_date": start_date,
        "end_date": end_date,
        "symbols": ",".join(source.symbols),
        "base": source.base,
    }
    if source.access_key:
        params["access_key"] = source.access_key
    query = urlencode(params)
    return f"{source.history_url}?{query}"


def fetch_metals_rates(source: MetalsSource) -> dict:
    url = build_metals_url(source)
    payload = _read_json(url)
    rates = payload
    for key in source.json_path.split("."):
        rates = rates[key]
    return {symbol: float(rates[symbol]) for symbol in source.symbols}


def fetch_metals_history(
    source: MetalsSource, start_date: str, end_date: str
) -> dict[str, list[float]]:
    url = build_metals_history_url(source, start_date, end_date)
    payload = _read_json(url)
    rates = payload
    for key in source.history_json_path.split("."):
        rates = rates[key]
    history: dict[str, list[float]] = {symbol: [] for symbol in source.symbols}
    for date_key in sorted(rates.keys()):
        day_rates = rates[date_key]
        for symbol in source.symbols:
            if symbol in day_rates:
                history[symbol].append(float(day_rates[symbol]))
    return history
