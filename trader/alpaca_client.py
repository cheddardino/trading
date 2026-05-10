"""
Thin wrapper around alpaca-py for order submission and account queries.
LIVE SWAP: change ALPACA_BASE_URL in .env from paper to live endpoint.
"""
import logging
from functools import lru_cache

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest, GetOrdersRequest
from alpaca.trading.models import Order, TradeAccount

from optimizer.config import ALPACA_API_KEY, ALPACA_SECRET_KEY, ALPACA_BASE_URL

logger = logging.getLogger(__name__)

# paper=True when the URL contains "paper"  —  LIVE SWAP: set paper=False
_IS_PAPER = "paper" in ALPACA_BASE_URL.lower()


@lru_cache(maxsize=1)
def get_trading_client() -> TradingClient:
    logger.info("Connecting to Alpaca (%s)", "PAPER" if _IS_PAPER else "LIVE")  # LIVE SWAP: verify log says LIVE
    return TradingClient(ALPACA_API_KEY, ALPACA_SECRET_KEY, paper=_IS_PAPER)


def get_account() -> TradeAccount:
    return get_trading_client().get_account()


def get_equity() -> float:
    return float(get_account().equity)


def get_buying_power() -> float:
    return float(get_account().buying_power)


def submit_market_order(symbol: str, qty: float, side: str) -> Order:
    """
    Submit a market order. side must be 'buy' or 'sell'.
    qty is number of shares (fractional supported for supported symbols).
    """
    order_side = OrderSide.BUY if side.lower() == "buy" else OrderSide.SELL

    request = MarketOrderRequest(
        symbol=symbol,
        qty=round(qty, 6),
        side=order_side,
        time_in_force=TimeInForce.DAY,
    )

    client = get_trading_client()
    order = client.submit_order(request)
    logger.info("Submitted %s %s %.4f shares — order_id=%s", side.upper(), symbol, qty, order.id)
    return order


def get_open_positions() -> dict[str, dict]:
    """Returns {symbol: {qty, market_value, avg_entry_price}} for all open positions."""
    client = get_trading_client()
    positions = client.get_all_positions()
    return {
        p.symbol: {
            "qty":             float(p.qty),
            "market_value":    float(p.market_value),
            "avg_entry_price": float(p.avg_entry_price),
            "unrealized_pl":   float(p.unrealized_pl),
        }
        for p in positions
    }


def close_position(symbol: str) -> Order | None:
    """Close an entire position by symbol. Returns the closing order or None if no position."""
    client = get_trading_client()
    try:
        order = client.close_position(symbol)
        logger.info("Closed position for %s — order_id=%s", symbol, order.id)
        return order
    except Exception as exc:
        logger.warning("close_position(%s) failed: %s", symbol, exc)
        return None


def get_latest_trade_price(symbol: str) -> float:
    """Returns the latest trade price from Alpaca data API."""
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockLatestTradeRequest

    data_client = StockHistoricalDataClient(ALPACA_API_KEY, ALPACA_SECRET_KEY)
    req = StockLatestTradeRequest(symbol_or_symbols=symbol)
    trade = data_client.get_stock_latest_trade(req)
    return float(trade[symbol].price)
