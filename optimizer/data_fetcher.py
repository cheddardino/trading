"""
Pulls OHLCV bars from Alpaca historical data API.
Returns a dict[symbol -> pd.DataFrame] with columns: open, high, low, close, volume.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict

import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from tenacity import retry, stop_after_attempt, wait_exponential

from optimizer.config import (
    ALPACA_API_KEY,
    ALPACA_SECRET_KEY,
    LOOKBACK_DAYS,
    SYMBOLS,
)

logger = logging.getLogger(__name__)

_client: StockHistoricalDataClient | None = None


def _get_client() -> StockHistoricalDataClient:
    global _client
    if _client is None:
        _client = StockHistoricalDataClient(ALPACA_API_KEY, ALPACA_SECRET_KEY)
    return _client


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=2, min=2, max=30))
def fetch_bars(
    symbols: list[str] | None = None,
    lookback_days: int | None = None,
    timeframe: TimeFrame = TimeFrame.Day,
) -> Dict[str, pd.DataFrame]:
    """Return OHLCV DataFrames keyed by symbol, indexed by timestamp."""
    symbols = symbols or SYMBOLS
    lookback_days = lookback_days or LOOKBACK_DAYS

    end   = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=lookback_days)

    logger.info("Fetching %d-day bars for %s", lookback_days, symbols)

    request = StockBarsRequest(
        symbol_or_symbols=symbols,
        timeframe=timeframe,
        start=start,
        end=end,
        adjustment="all",       # corporate-action adjusted
        feed="iex",             # IEX feed — no extra subscription required
    )

    bars = _get_client().get_stock_bars(request).df

    result: Dict[str, pd.DataFrame] = {}
    for symbol in symbols:
        try:
            df = bars.loc[symbol].copy() if symbol in bars.index.get_level_values(0) else pd.DataFrame()
            if df.empty:
                logger.warning("No data returned for %s", symbol)
                continue
            df.index = pd.to_datetime(df.index)
            df = df[["open", "high", "low", "close", "volume"]].sort_index()
            df = df.dropna()
            result[symbol] = df
            logger.info("  %s: %d bars (%s → %s)", symbol, len(df), df.index[0].date(), df.index[-1].date())
        except Exception as exc:
            logger.error("Failed to process bars for %s: %s", symbol, exc)

    return result
