from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class LiveSource:
    symbol: str
    asset_type: str
    horizon: str
    endpoint: str
    json_path: str


def _read_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "SignalBot/1.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def _extract_path(payload: object, path: str) -> float:
    current = payload
    for key in path.split("."):
        if isinstance(current, list):
            current = current[int(key)]
        else:
            current = current[key]
    return float(current)


def fetch_price(source: LiveSource) -> float:
    payload = _read_json(source.endpoint)
    return _extract_path(payload, source.json_path)
