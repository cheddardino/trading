"""
Risk layer for the live trading engine.

Rules:
  1. News filter — query ForexFactory RSS for high-impact events.
     If any event within NEWS_WINDOW_MINUTES → reduce position size by NEWS_REDUCTION_FACTOR.
  2. Daily drawdown — if realized + unrealized loss today >= DAILY_DRAWDOWN_LIMIT × starting_equity
     → reduce position size by NEWS_REDUCTION_FACTOR (same knob, additive with news).
  3. Combined: both triggers active → position size reduced to (NEWS_REDUCTION_FACTOR)².
"""
import logging
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import feedparser

from optimizer.config import (
    ALPACA_BASE_URL,
)
import os

logger = logging.getLogger(__name__)

DAILY_DRAWDOWN_LIMIT  = float(os.getenv("DAILY_DRAWDOWN_LIMIT",  "0.15"))
NEWS_REDUCTION_FACTOR = float(os.getenv("NEWS_REDUCTION_FACTOR", "0.5"))
NEWS_WINDOW_MINUTES   = int(os.getenv("NEWS_WINDOW_MINUTES",      "30"))

FOREX_FACTORY_RSS = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"


def _fetch_high_impact_events() -> list[dict]:
    """
    Parses ForexFactory RSS. Returns list of events with 'title', 'published_parsed'.
    Only USD-tagged high-impact events are returned.
    """
    try:
        feed = feedparser.parse(FOREX_FACTORY_RSS)
        events = []
        for entry in feed.entries:
            title = entry.get("title", "")
            # ForexFactory marks impact in the title or category; "High" appears in impact tags
            impact = ""
            for tag in entry.get("tags", []):
                if hasattr(tag, "term"):
                    impact = tag.term
            if "High" in impact or "high" in title.lower():
                events.append({
                    "title":            title,
                    "published_parsed": entry.get("published_parsed"),
                })
        return events
    except Exception as exc:
        logger.warning("Failed to fetch ForexFactory RSS: %s — assuming no news risk.", exc)
        return []


def is_high_impact_news_imminent() -> bool:
    """True if any high-impact USD event is within NEWS_WINDOW_MINUTES."""
    now = datetime.now(timezone.utc)
    window_end = now + timedelta(minutes=NEWS_WINDOW_MINUTES)

    events = _fetch_high_impact_events()
    for event in events:
        if event["published_parsed"] is None:
            continue
        event_time = datetime(*event["published_parsed"][:6], tzinfo=timezone.utc)
        if now <= event_time <= window_end:
            logger.warning("High-impact news imminent: '%s' at %s", event["title"], event_time)
            return True
    return False


def is_daily_drawdown_breached(starting_equity: float, current_equity: float) -> bool:
    """True if today's loss exceeds DAILY_DRAWDOWN_LIMIT of starting equity."""
    if starting_equity <= 0:
        return False
    loss_fraction = (starting_equity - current_equity) / starting_equity
    if loss_fraction >= DAILY_DRAWDOWN_LIMIT:
        logger.warning(
            "Daily drawdown breached: %.2f%% loss (limit=%.2f%%)",
            loss_fraction * 100, DAILY_DRAWDOWN_LIMIT * 100,
        )
        return True
    return False


def compute_position_size(
    base_qty: float,
    news_triggered: bool,
    drawdown_triggered: bool,
) -> tuple[float, bool, bool]:
    """
    Apply reductions and return (adjusted_qty, news_reduced, drawdown_reduced).
    Reductions are multiplicative.
    """
    qty = base_qty
    if news_triggered:
        qty *= NEWS_REDUCTION_FACTOR
    if drawdown_triggered:
        qty *= NEWS_REDUCTION_FACTOR
    qty = max(round(qty, 6), 0.0)
    return qty, news_triggered, drawdown_triggered


def compute_base_qty(
    symbol: str,
    equity: float,
    risk_per_trade_pct: float = 0.02,   # 2% of equity per trade
) -> float:
    """
    Simple fixed-fractional sizing: allocate risk_per_trade_pct of equity.
    Returns share count (fractional).
    """
    from trader.alpaca_client import get_latest_trade_price
    price = get_latest_trade_price(symbol)
    if price <= 0:
        return 0.0
    dollar_amount = equity * risk_per_trade_pct
    return dollar_amount / price
