from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from signalbot.analysis import AnalysisResult, AssetObservation, analyze_asset
from signalbot.backtest import backtest_asset
from signalbot.exchange_api import ExchangeKlineSource, fetch_exchange_closes
from signalbot.market import load_snapshot
from signalbot.metal_api import MetalsSource, fetch_metals_history, fetch_metals_rates
from signalbot.public_api import PublicKlineSource, fetch_binance_closes


def _read_json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "SignalBot/1.0"})
    with urlopen(request, timeout=30) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def _post_json(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "SignalBot/1.0"},
    )
    with urlopen(request, timeout=30) as response:
        body = response.read().decode("utf-8")
    return json.loads(body)


def _build_metals_source(source_path: Path) -> MetalsSource:
    payload = json.loads(source_path.read_text(encoding="utf-8"))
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


def _metals_prices(source_path: Path, symbol: str) -> list[float]:
    source = _build_metals_source(source_path)
    config = json.loads(source_path.read_text(encoding="utf-8"))
    history_cfg = config.get("history", {})
    prices: list[float] = []
    start_date = history_cfg.get("start_date")
    end_date = history_cfg.get("end_date")
    if source.history_url and start_date and end_date:
        history = fetch_metals_history(source, start_date, end_date)
        prices = history.get(symbol, [])
    latest = fetch_metals_rates(source)
    if symbol in latest:
        prices = prices + [latest[symbol]]
    return prices


def _format_float(value: float | None, decimals: int = 4) -> str:
    if value is None:
        return "-"
    return f"{value:.{decimals}f}"


def _format_list(values: list[float]) -> str:
    if not values:
        return "-"
    return ", ".join(_format_float(value) for value in values)


def _safe_format(template: str, values: dict) -> str:
    try:
        return template.format(**values)
    except KeyError as exc:
        missing = exc.args[0]
        return template.replace(f"{{{missing}}}", "-").format(**values)


def _direction_label(signal: str) -> str:
    if signal == "buy":
        return "BUY/LONG"
    if signal == "sell":
        return "SELL/SHORT"
    if signal == "reduce":
        return "REDUCE"
    return "HOLD"


def _format_result(
    result: AnalysisResult, template: str | None = None, extra_fields: dict | None = None
) -> str:
    tp_values = result.take_profits + [None] * (4 - len(result.take_profits))
    values = {
        "symbol": result.symbol,
        "horizon": result.horizon,
        "trend": result.trend,
        "risk_level": result.risk_level,
        "signal": result.signal,
        "direction": _direction_label(result.signal),
        "confidence": f"{result.confidence:.2f}",
        "signal_reason": result.signal_reason,
        "entry_price": _format_float(result.entry_price),
        "entry2": "-",
        "stop_loss": _format_float(result.stop_loss),
        "take_profits": _format_list(result.take_profits),
        "tp1": _format_float(tp_values[0]),
        "tp2": _format_float(tp_values[1]),
        "tp3": _format_float(tp_values[2]),
        "tp4": _format_float(tp_values[3]),
        "leverage": result.leverage,
        "risk_percent": f"{result.risk_percent:.2f}",
        "summary": result.summary,
    }
    if extra_fields:
        values.update(extra_fields)
    if template:
        return _safe_format(template, values)
    parts = [
        f"نماد: {values['symbol']}",
        f"افق: {values['horizon']}",
        f"روند: {values['trend']} | ریسک: {values['risk_level']}",
        f"سیگنال: {values['signal']} (اطمینان {values['confidence']})",
        f"توضیح: {values['signal_reason']}",
        f"ورود: {values['entry_price']} | حد ضرر: {values['stop_loss']}",
        f"تی‌پی‌ها: {values['take_profits']}",
        f"خلاصه: {values['summary']}",
    ]
    return "\n".join(parts)


def _find_snapshot_observation(path: Path, symbol: str) -> AssetObservation | None:
    snapshot = load_snapshot(path)
    for observation in snapshot.observations:
        if observation.symbol.lower() == symbol.lower():
            return observation
    return None


def _public_observation(symbol: str, interval: str, limit: int, horizon: str) -> AssetObservation:
    source = PublicKlineSource(
        symbol=symbol,
        asset_type="crypto",
        horizon=horizon,
        interval=interval,
        limit=limit,
    )
    closes = fetch_binance_closes(source)
    return AssetObservation(
        symbol=f"{symbol}-{interval}",
        asset_type=closes["asset_type"],
        horizon=horizon,
        prices=closes["prices"],
    )


def _exchange_observation(source_cfg: dict) -> AssetObservation:
    api_key = os.getenv(source_cfg.get("api_key_env", ""))
    api_secret = os.getenv(source_cfg.get("api_secret_env", ""))
    source = ExchangeKlineSource(
        name=source_cfg.get("name", "exchange"),
        base_url=source_cfg["base_url"],
        endpoint=source_cfg["endpoint"],
        symbol=source_cfg["symbol"],
        interval=source_cfg["interval"],
        limit=source_cfg.get("limit", 200),
        api_key=api_key,
        api_secret=api_secret,
        api_key_header=source_cfg.get("api_key_header", "X-API-KEY"),
        json_path=source_cfg.get("json_path", ""),
        close_index=source_cfg.get("close_index", 4),
    )
    closes = fetch_exchange_closes(source)
    return AssetObservation(
        symbol=f"{source.symbol}-{source.interval}",
        asset_type=closes["asset_type"],
        horizon=source_cfg.get("horizon", "کوتاه مدت"),
        prices=closes["prices"],
    )


def _observation_from_config(config: dict, query: str) -> AssetObservation | None:
    sources = config.get("sources", {})
    source_cfg = sources.get(query.lower())
    if source_cfg is None:
        return None
    source_type = source_cfg.get("type")
    if source_type == "snapshot":
        symbol = source_cfg.get("symbol", query)
        snapshot = Path(source_cfg["snapshot"])
        return _find_snapshot_observation(snapshot, symbol)
    if source_type == "public":
        return _public_observation(
            symbol=source_cfg["symbol"],
            interval=source_cfg.get("interval", "1h"),
            limit=source_cfg.get("limit", 200),
            horizon=source_cfg.get("horizon", "کوتاه مدت"),
        )
    if source_type == "metals":
        prices = _metals_prices(Path(source_cfg["source_file"]), source_cfg["symbol"])
        return AssetObservation(
            symbol=source_cfg["symbol"],
            asset_type="metals",
            horizon=source_cfg.get("horizon", "بلند مدت"),
            prices=prices,
        )
    if source_type == "exchange":
        return _exchange_observation(source_cfg)
    return None


def _dynamic_crypto_observation(config: dict, query: str) -> AssetObservation | None:
    default_public = config.get("default_public")
    if not default_public:
        return None
    symbol = query.upper()
    if not symbol.endswith("USDT"):
        symbol = f"{symbol}USDT"
    return _public_observation(
        symbol=symbol,
        interval=default_public.get("interval", "1h"),
        limit=default_public.get("limit", 200),
        horizon=default_public.get("horizon", "کوتاه مدت"),
    )


def _bot_help() -> str:
    return (
        "دستورات:\n"
        "/analyze <نام> برای تحلیل (مثلاً /analyze gold یا /analyze BTC)\n"
        "/backtest <نام> برای بک‌تست سریع (مثلاً /backtest BTC)\n"
        "/list برای لیست کلیدهای قابل تحلیل\n"
        "/help برای راهنما"
    )


def _build_message(
    result: AnalysisResult, template: str | None, extra_fields: dict | None
) -> str:
    return _format_result(result, template=template, extra_fields=extra_fields)


def _format_backtest(summary: dict) -> str:
    return (
        "Backtest\n"
        f"نماد: {summary.get('symbol')}\n"
        f"تعداد معاملات: {summary.get('total_trades')}\n"
        f"درصد برد: {summary.get('win_rate')}%\n"
        f"میانگین بازده: {summary.get('avg_return_percent')}%\n"
        f"بهترین معامله: {summary.get('best_trade_percent')}%\n"
        f"بدترین معامله: {summary.get('worst_trade_percent')}%"
    )


def _poll_updates(base_url: str, offset: int) -> list[dict]:
    url = f"{base_url}/getUpdates?{urlencode({'timeout': 30, 'offset': offset})}"
    payload = _read_json(url)
    if not payload.get("ok"):
        return []
    return payload.get("result", [])


def _send_message(base_url: str, chat_id: int, text: str) -> None:
    _post_json(f"{base_url}/sendMessage", {"chat_id": chat_id, "text": text})


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SignalBot Telegram: respond to analysis requests."
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to Telegram bot config JSON.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=2.0,
        help="Seconds between polling cycles (default: 2).",
    )
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    token = os.getenv(config.get("token_env", "TELEGRAM_BOT_TOKEN"))
    if not token:
        raise SystemExit("Missing Telegram bot token env.")
    base_url = f"https://api.telegram.org/bot{token}"
    allowed_ids = set(config.get("allowed_chat_ids", []))
    channel_chat_id = config.get("channel_chat_id")
    post_to_channel = bool(config.get("post_to_channel", False))
    static_fields = config.get("static_fields", {})
    backtest_cfg = config.get("backtest", {})
    backtest_window = int(backtest_cfg.get("window", 5))
    backtest_forward = int(backtest_cfg.get("forward_steps", 3))

    offset = 0
    while True:
        updates = _poll_updates(base_url, offset)
        for update in updates:
            offset = max(offset, update.get("update_id", 0) + 1)
            message = update.get("message", {})
            chat = message.get("chat", {})
            chat_id = chat.get("id")
            if not chat_id:
                continue
            if allowed_ids and chat_id not in allowed_ids:
                continue
            text = (message.get("text") or "").strip()
            if not text:
                continue
            if text.startswith("/help"):
                _send_message(base_url, chat_id, _bot_help())
                continue
            if text.startswith("/list"):
                keys = sorted(config.get("sources", {}).keys())
                _send_message(base_url, chat_id, "کلیدها: " + ", ".join(keys))
                continue
            if text.startswith("/analyze"):
                parts = text.split(maxsplit=1)
                if len(parts) < 2:
                    _send_message(base_url, chat_id, "لطفاً نام نماد را بفرست.")
                    continue
                query = parts[1].strip()
                observation = _observation_from_config(config, query)
                if observation is None:
                    observation = _dynamic_crypto_observation(config, query)
                if observation is None:
                    _send_message(
                        base_url,
                        chat_id,
                        "نماد پیدا نشد. از /list استفاده کنید یا نماد کریپتو بفرستید.",
                    )
                else:
                    result = analyze_asset(observation)
                    message_text = _build_message(
                        result, config.get("message_template"), static_fields
                    )
                    _send_message(base_url, chat_id, message_text)
                    if post_to_channel and channel_chat_id:
                        _send_message(base_url, channel_chat_id, message_text)
                continue
            if text.startswith("/backtest"):
                parts = text.split(maxsplit=1)
                if len(parts) < 2:
                    _send_message(base_url, chat_id, "لطفاً نام نماد را بفرست.")
                    continue
                query = parts[1].strip()
                observation = _observation_from_config(config, query)
                if observation is None:
                    observation = _dynamic_crypto_observation(config, query)
                if observation is None:
                    _send_message(
                        base_url,
                        chat_id,
                        "نماد پیدا نشد. از /list استفاده کنید یا نماد کریپتو بفرستید.",
                    )
                else:
                    summary, _ = backtest_asset(
                        observation,
                        window=backtest_window,
                        forward_steps=backtest_forward,
                    )
                    _send_message(base_url, chat_id, _format_backtest(summary.__dict__))
                continue
            _send_message(base_url, chat_id, _bot_help())
        time.sleep(max(args.poll_interval, 0.5))


if __name__ == "__main__":
    main()
