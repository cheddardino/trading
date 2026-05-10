"""
Logs trades (entry, exit, PnL, slippage) to Supabase `trades` table.
"""
import logging
from datetime import datetime, timezone

from supabase import create_client, Client

from optimizer.config import SUPABASE_URL, SUPABASE_KEY

logger = logging.getLogger(__name__)

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client


def log_entry(
    alpaca_order_id: str,
    optimizer_run_id: int,
    symbol: str,
    strategy_name: str,
    side: str,
    qty: float,
    entry_price: float,
    news_reduced: bool,
    drawdown_reduced: bool,
    parameters_snapshot: dict,
    raw_order: dict,
) -> int:
    """Insert a new trade row (open status). Returns the trade id."""
    payload = {
        "alpaca_order_id":     alpaca_order_id,
        "optimizer_run_id":    optimizer_run_id,
        "symbol":              symbol,
        "strategy_name":       strategy_name,
        "side":                side,
        "qty":                 qty,
        "entry_price":         entry_price,
        "entry_at":            datetime.now(timezone.utc).isoformat(),
        "status":              "open",
        "news_reduced":        news_reduced,
        "drawdown_reduced":    drawdown_reduced,
        "parameters_snapshot": parameters_snapshot,
        "raw_order":           raw_order,
    }
    db = _get_client()
    response = db.table("trades").insert(payload).execute()
    if not response.data:
        raise RuntimeError(f"Failed to log trade entry: {response}")
    trade_id = response.data[0]["id"]
    logger.info("Logged entry: trade_id=%d  %s %s %.4f @ %.4f", trade_id, side, symbol, qty, entry_price)
    return trade_id


def log_exit(
    trade_id: int,
    exit_price: float,
    exit_order_id: str | None = None,
) -> None:
    """Update an existing trade row with exit price and computed PnL."""
    db = _get_client()
    # Fetch entry to compute PnL
    row = db.table("trades").select("entry_price,qty,side").eq("id", trade_id).single().execute()
    if not row.data:
        logger.error("Cannot find trade id=%d to log exit", trade_id)
        return

    entry_price = float(row.data["entry_price"])
    qty         = float(row.data["qty"])
    side        = row.data["side"]

    if side == "buy":
        pnl = (exit_price - entry_price) * qty
    else:
        pnl = (entry_price - exit_price) * qty

    pnl_pct = (exit_price - entry_price) / entry_price if entry_price else 0.0
    slippage_pct = abs(exit_price - entry_price) / entry_price if entry_price else 0.0

    update = {
        "exit_price":   exit_price,
        "exit_at":      datetime.now(timezone.utc).isoformat(),
        "pnl":          round(pnl, 6),
        "pnl_pct":      round(pnl_pct, 6),
        "slippage_pct": round(slippage_pct, 6),
        "status":       "closed",
    }
    if exit_order_id:
        update["raw_order"] = {"exit_order_id": exit_order_id}

    db.table("trades").update(update).eq("id", trade_id).execute()
    logger.info("Logged exit: trade_id=%d  exit=%.4f  pnl=%.4f  slippage=%.4f%%",
                trade_id, exit_price, pnl, slippage_pct * 100)


def get_today_pnl() -> float:
    """Sum of closed trade PnL for today (UTC). Used by daily drawdown check."""
    from datetime import date
    today = date.today().isoformat()
    db = _get_client()
    response = (
        db.table("trades")
        .select("pnl")
        .eq("status", "closed")
        .gte("exit_at", today)
        .execute()
    )
    return sum(float(r["pnl"] or 0) for r in response.data)
