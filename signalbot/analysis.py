from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, pstdev
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class AssetObservation:
    symbol: str
    asset_type: str
    prices: List[float]
    horizon: str


@dataclass(frozen=True)
class AnalysisResult:
    symbol: str
    asset_type: str
    horizon: str
    trend: str
    change_percent: float
    volatility_percent: float
    risk_level: str
    signal: str
    signal_reason: str
    basis: str
    confidence: float
    filters: List[str]
    entry_price: Optional[float]
    stop_loss: Optional[float]
    take_profits: List[float]
    leverage: str
    risk_percent: float
    exit_note: str
    summary: str


def _safe_pct(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return 0.0
    return (numerator / denominator) * 100


def _trend_label(change_percent: float) -> str:
    if change_percent > 1.5:
        return "up"
    if change_percent < -1.5:
        return "down"
    return "sideways"


def _risk_level(volatility_percent: float) -> str:
    if volatility_percent >= 4.0:
        return "high"
    if volatility_percent >= 1.5:
        return "medium"
    return "low"


def _summarize(trend: str, risk_level: str, horizon: str) -> str:
    if trend == "up" and risk_level == "low":
        return f"Momentum مثبت با ریسک پایین در افق {horizon}."
    if trend == "up" and risk_level == "high":
        return f"صعود پرنوسان در افق {horizon}; مدیریت ریسک ضروری است."
    if trend == "down" and risk_level == "high":
        return f"فشار فروش و نوسان بالا در افق {horizon}."
    if trend == "down":
        return f"روند نزولی ملایم در افق {horizon}."
    return f"حرکت خنثی با ریسک {risk_level} در افق {horizon}."


def _rsi(prices: List[float], period: int = 14) -> Optional[float]:
    if len(prices) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(-period, 0):
        change = prices[i] - prices[i - 1]
        if change >= 0:
            gains.append(change)
        else:
            losses.append(abs(change))
    avg_gain = sum(gains) / period if gains else 0.0
    avg_loss = sum(losses) / period if losses else 0.0
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _atr_proxy(prices: List[float], period: int = 14) -> Optional[float]:
    if len(prices) < period + 1:
        return None
    true_ranges = []
    for i in range(-period, 0):
        true_ranges.append(abs(prices[i] - prices[i - 1]))
    return sum(true_ranges) / period if true_ranges else None


def _signal(
    trend: str,
    risk_level: str,
    change_percent: float,
    rsi_value: Optional[float],
) -> tuple[str, str, List[str], float]:
    filters: List[str] = []
    confidence = 0.5
    if rsi_value is None:
        filters.append("RSI ناکافی")
    else:
        filters.append(f"RSI={rsi_value:.1f}")

    if trend == "up" and risk_level in {"low", "medium"}:
        if rsi_value is not None and rsi_value >= 70:
            return "hold", "روند مثبت است اما RSI در ناحیه اشباع خرید است.", filters, 0.4
        reason = "روند صعودی با ریسک کنترل‌شده مشاهده شد."
        if change_percent >= 3:
            reason = "شتاب مثبت و ریسک قابل‌قبول ثبت شد."
            confidence = 0.7
        return "buy", reason, filters, confidence
    if trend == "down" and risk_level == "high":
        if rsi_value is not None and rsi_value <= 30:
            return "hold", "روند نزولی است اما RSI در ناحیه اشباع فروش است.", filters, 0.4
        return "sell", "روند نزولی همراه با نوسان بالا است.", filters, 0.6
    if trend == "down":
        return "reduce", "کاهش ملایم قیمت دیده می‌شود.", filters, 0.5
    return "hold", "سیگنال قوی برای ورود یا خروج دیده نشد.", filters, 0.3


def _basis_text(
    trend: str,
    change_percent: float,
    volatility_percent: float,
    risk_level: str,
    horizon: str,
    rsi_value: Optional[float],
    atr_proxy: Optional[float],
) -> str:
    rsi_text = f"RSI {rsi_value:.1f}" if rsi_value is not None else "RSI نامشخص"
    atr_text = f"ATR≈{atr_proxy:.2f}" if atr_proxy is not None else "ATR نامشخص"
    return (
        "سیگنال بر اساس تغییر درصدی قیمت، نوسان تاریخی و برچسب روند در افق "
        f"{horizon} تولید شده است؛ تغییر {change_percent:.2f}%، "
        f"نوسان {volatility_percent:.2f}%، ریسک {risk_level}، روند {trend}، "
        f"{rsi_text} و {atr_text}. "
        "سطوح ورود/خروج نیز به‌صورت قاعده‌محور از نوسان تاریخی تخمین زده شده‌اند."
    )


def _risk_percent(risk_level: str) -> float:
    if risk_level == "high":
        return 2.5
    if risk_level == "medium":
        return 1.8
    return 1.0


def _leverage_hint(risk_level: str, signal: str) -> str:
    if signal not in {"buy", "sell"}:
        return "none"
    if risk_level == "high":
        return "1x"
    if risk_level == "medium":
        return "1x-2x"
    return "2x-4x"


def _trade_plan(
    last_price: float,
    volatility_percent: float,
    signal: str,
) -> tuple[Optional[float], Optional[float], List[float], str]:
    if signal not in {"buy", "sell"}:
        return None, None, [], "فاقد ستاپ قطعی برای ورود/خروج."

    base_move = max(1.0, min(6.0, volatility_percent * 1.2))
    stop_move = max(0.8, min(4.0, volatility_percent * 0.9))

    if signal == "buy":
        entry_price = last_price
        stop_loss = last_price * (1 - stop_move / 100)
        take_profits = [
            last_price * (1 + base_move / 100),
            last_price * (1 + (2 * base_move) / 100),
            last_price * (1 + (3 * base_move) / 100),
        ]
        exit_note = "حد ضرر زیر قیمت ورود و تی‌پی‌های سه‌پله‌ای بالاتر قرار گرفت."
        return entry_price, stop_loss, take_profits, exit_note

    entry_price = last_price
    stop_loss = last_price * (1 + stop_move / 100)
    take_profits = [
        last_price * (1 - base_move / 100),
        last_price * (1 - (2 * base_move) / 100),
        last_price * (1 - (3 * base_move) / 100),
    ]
    exit_note = "حد ضرر بالای قیمت ورود و تی‌پی‌های سه‌پله‌ای پایین‌تر قرار گرفت."
    return entry_price, stop_loss, take_profits, exit_note


def analyze_asset(observation: AssetObservation) -> AnalysisResult:
    prices = observation.prices
    if len(prices) < 2:
        return AnalysisResult(
            symbol=observation.symbol,
            asset_type=observation.asset_type,
            horizon=observation.horizon,
            trend="insufficient-data",
            change_percent=0.0,
            volatility_percent=0.0,
            risk_level="unknown",
            signal="no-signal",
            signal_reason="داده کافی برای ارائه سیگنال وجود ندارد.",
            basis="سیگنال به دلیل کمبود داده تولید نشد.",
            confidence=0.0,
            filters=["داده ناکافی"],
            entry_price=None,
            stop_loss=None,
            take_profits=[],
            leverage="none",
            risk_percent=0.0,
            exit_note="فاقد ستاپ قطعی برای ورود/خروج.",
            summary="داده کافی برای تحلیل وجود ندارد.",
        )

    first_price = prices[0]
    last_price = prices[-1]
    change_percent = _safe_pct(last_price - first_price, first_price)
    avg_price = mean(prices)
    volatility_percent = _safe_pct(pstdev(prices), avg_price) if avg_price else 0.0
    trend = _trend_label(change_percent)
    risk_level = _risk_level(volatility_percent)
    rsi_value = _rsi(prices)
    atr_proxy = _atr_proxy(prices)
    signal, signal_reason, filters, confidence = _signal(
        trend, risk_level, change_percent, rsi_value
    )
    entry_price, stop_loss, take_profits, exit_note = _trade_plan(
        last_price=last_price,
        volatility_percent=volatility_percent,
        signal=signal,
    )
    risk_percent = _risk_percent(risk_level)
    leverage = _leverage_hint(risk_level, signal)
    basis = _basis_text(
        trend=trend,
        change_percent=change_percent,
        volatility_percent=volatility_percent,
        risk_level=risk_level,
        horizon=observation.horizon,
        rsi_value=rsi_value,
        atr_proxy=atr_proxy,
    )
    summary = _summarize(trend, risk_level, observation.horizon)

    return AnalysisResult(
        symbol=observation.symbol,
        asset_type=observation.asset_type,
        horizon=observation.horizon,
        trend=trend,
        change_percent=round(change_percent, 2),
        volatility_percent=round(volatility_percent, 2),
        risk_level=risk_level,
        signal=signal,
        signal_reason=signal_reason,
        basis=basis,
        confidence=confidence,
        filters=filters,
        entry_price=round(entry_price, 2) if entry_price is not None else None,
        stop_loss=round(stop_loss, 2) if stop_loss is not None else None,
        take_profits=[round(level, 2) for level in take_profits],
        leverage=leverage,
        risk_percent=risk_percent,
        exit_note=exit_note,
        summary=summary,
    )


def analyze_portfolio(observations: Iterable[AssetObservation]) -> List[AnalysisResult]:
    return [analyze_asset(observation) for observation in observations]
