from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class PublicKlineSource:
    symbol: str
    asset_type: str
    horizon: str
    interval: str
    limit: int = 200


BINANCE_BASE = "https://api.binance.com/api/v3/klines"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(url: str) -> object:
    request = Request(url, headers={"User-Agent": "SignalBot/1.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def build_binance_klines_url(symbol: str, interval: str, limit: int) -> str:
    query = urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    return f"{BINANCE_BASE}?{query}"


def fetch_binance_closes(source: PublicKlineSource) -> dict:
    url = build_binance_klines_url(source.symbol, source.interval, source.limit)
    payload = _read_json(url)
    closes = [float(item[4]) for item in payload]
    return {
        "symbol": source.symbol,
        "asset_type": source.asset_type,
        "horizon": source.horizon,
        "interval": source.interval,
        "prices": closes,
        "generated_at": _now_iso(),
    }
