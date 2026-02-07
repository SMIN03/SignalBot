from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List

from .analysis import AssetObservation, AnalysisResult, analyze_asset


@dataclass(frozen=True)
class BacktestSummary:
    symbol: str
    asset_type: str
    horizon: str
    window: int
    forward_steps: int
    total_trades: int
    win_rate: float
    avg_return_percent: float
    best_trade_percent: float
    worst_trade_percent: float


def _trade_return(signal: str, entry: float, future: float) -> float:
    if entry == 0:
        return 0.0
    if signal == "buy":
        return (future - entry) / entry * 100
    if signal in {"sell", "reduce"}:
        return (entry - future) / entry * 100
    return 0.0


def _score_trades(trades: List[float]) -> Dict[str, float]:
    if not trades:
        return {
            "total_trades": 0,
            "win_rate": 0.0,
            "avg_return_percent": 0.0,
            "best_trade_percent": 0.0,
            "worst_trade_percent": 0.0,
        }

    wins = sum(1 for trade in trades if trade > 0)
    return {
        "total_trades": len(trades),
        "win_rate": round((wins / len(trades)) * 100, 2),
        "avg_return_percent": round(sum(trades) / len(trades), 2),
        "best_trade_percent": round(max(trades), 2),
        "worst_trade_percent": round(min(trades), 2),
    }


def backtest_asset(
    observation: AssetObservation,
    window: int = 5,
    forward_steps: int = 3,
) -> tuple[BacktestSummary, List[AnalysisResult]]:
    prices = observation.prices
    trades: List[float] = []
    signals: List[AnalysisResult] = []

    if len(prices) < window + forward_steps + 1:
        summary = BacktestSummary(
            symbol=observation.symbol,
            asset_type=observation.asset_type,
            horizon=observation.horizon,
            window=window,
            forward_steps=forward_steps,
            total_trades=0,
            win_rate=0.0,
            avg_return_percent=0.0,
            best_trade_percent=0.0,
            worst_trade_percent=0.0,
        )
        return summary, signals

    for index in range(window, len(prices) - forward_steps):
        window_prices = prices[index - window : index + 1]
        analysis = analyze_asset(
            AssetObservation(
                symbol=observation.symbol,
                asset_type=observation.asset_type,
                prices=window_prices,
                horizon=observation.horizon,
            )
        )
        signals.append(analysis)
        if analysis.signal in {"buy", "sell", "reduce"}:
            entry_price = window_prices[-1]
            future_price = prices[index + forward_steps]
            trades.append(_trade_return(analysis.signal, entry_price, future_price))

    metrics = _score_trades(trades)
    summary = BacktestSummary(
        symbol=observation.symbol,
        asset_type=observation.asset_type,
        horizon=observation.horizon,
        window=window,
        forward_steps=forward_steps,
        total_trades=metrics["total_trades"],
        win_rate=metrics["win_rate"],
        avg_return_percent=metrics["avg_return_percent"],
        best_trade_percent=metrics["best_trade_percent"],
        worst_trade_percent=metrics["worst_trade_percent"],
    )
    return summary, signals


def backtest_portfolio(
    observations: Iterable[AssetObservation],
    window: int = 5,
    forward_steps: int = 3,
) -> Dict[str, object]:
    summaries = []
    details = {}
    for observation in observations:
        summary, signals = backtest_asset(observation, window, forward_steps)
        summaries.append(asdict(summary))
        details[observation.symbol] = [asdict(signal) for signal in signals]

    return {"summaries": summaries, "signals": details}
