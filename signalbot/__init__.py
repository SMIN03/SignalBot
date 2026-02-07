"""SignalBot: multi-asset market analysis helpers."""

from .analysis import (
    AnalysisResult,
    AssetObservation,
    analyze_asset,
    analyze_portfolio,
)
from .market import MarketSnapshot, load_snapshot
from .live import LiveSource, fetch_price
from .news import NewsSource, summarize_news
from .public_api import PublicKlineSource, fetch_binance_closes
from .exchange_api import ExchangeKlineSource, fetch_exchange_closes

__all__ = [
    "AnalysisResult",
    "AssetObservation",
    "analyze_asset",
    "analyze_portfolio",
    "MarketSnapshot",
    "load_snapshot",
    "LiveSource",
    "fetch_price",
    "NewsSource",
    "summarize_news",
    "PublicKlineSource",
    "fetch_binance_closes",
    "ExchangeKlineSource",
    "fetch_exchange_closes",
]
