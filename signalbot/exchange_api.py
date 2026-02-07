from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class ExchangeKlineSource:
    name: str
    base_url: str
    endpoint: str
    symbol: str
    interval: str
    limit: int
    api_key: str | None
    api_secret: str | None
    api_key_header: str = "X-API-KEY"
    json_path: str = ""
    close_index: int = 4


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _read_json(url: str, headers: dict[str, str]) -> object:
    request = Request(url, headers=headers)
    with urlopen(request, timeout=15) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def _sign(query: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256).hexdigest()


def _extract_path(payload: object, path: str) -> object:
    current = payload
    for key in path.split("."):
        if isinstance(current, list):
            current = current[int(key)]
        else:
            current = current[key]
    return current


def fetch_exchange_closes(source: ExchangeKlineSource) -> dict:
    params = {
        "symbol": source.symbol,
        "interval": source.interval,
        "limit": source.limit,
    }
    if source.api_secret:
        params["timestamp"] = _now_ms()
    query = urlencode(params)
    if source.api_secret:
        signature = _sign(query, source.api_secret)
        query = f"{query}&signature={signature}"

    url = f"{source.base_url}{source.endpoint}?{query}"
    headers = {"User-Agent": "SignalBot/1.0"}
    if source.api_key:
        headers[source.api_key_header] = source.api_key
    payload = _read_json(url, headers)

    data = _extract_path(payload, source.json_path) if source.json_path else payload
    closes = [float(item[source.close_index]) for item in data]
    return {
        "symbol": source.symbol,
        "asset_type": "crypto",
        "horizon": "کوتاه مدت",
        "interval": source.interval,
        "prices": closes,
    }
