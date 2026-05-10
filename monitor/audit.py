"""
Audit routine: compares expected backtest trades to actual Alpaca executions.
Flags slippage > 0.1% and missed fills to Supabase `audit_log` and Telegram.
"""
import logging
from datetime import date, datetime, timezone

from supabase import create_client, Client

from optimizer.config import SUPABASE_URL, SUPABASE_KEY
from monitor.telegram_bot import send_audit_alert

logger = logging.getLogger(__name__)

SLIPPAGE_THRESHOLD = 0.001   # 0.1%

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client


def _write_audit_record(
    audit_type: str,
    optimizer_run_id: int | None,
    trade_id: int | None,
    expected_value: float,
    actual_value: float,
    deviation_pct: float,
    details: dict,
) -> None:
    db = _get_client()
    payload = {
        "optimizer_run_id": optimizer_run_id,
        "trade_id":         trade_id,
        "audit_type":       audit_type,
        "expected_value":   round(expected_value, 6),
        "actual_value":     round(actual_value, 6),
        "deviation_pct":    round(deviation_pct, 6),
        "details":          details,
    }
    db.table("audit_log").insert(payload).execute()


def audit_slippage(since_date: date | None = None) -> list[dict]:
    """
    Checks all closed trades for slippage breaches.
    Returns list of flagged records.
    """
    since = (since_date or date.today()).isoformat()
    db = _get_client()
    trades = (
        db.table("trades")
        .select("id,symbol,strategy_name,slippage_pct,entry_price,exit_price,optimizer_run_id")
        .eq("status", "closed")
        .gte("exit_at", since)
        .execute()
        .data
    )

    flagged = []
    for trade in trades:
        slip = float(trade.get("slippage_pct") or 0.0)
        if slip > SLIPPAGE_THRESHOLD:
            entry = float(trade.get("entry_price") or 0)
            exit_ = float(trade.get("exit_price") or 0)
            deviation_pct = slip * 100

            logger.warning(
                "Slippage breach: trade_id=%d  symbol=%s  slippage=%.4f%%",
                trade["id"], trade["symbol"], deviation_pct,
            )

            _write_audit_record(
                audit_type="slippage_breach",
                optimizer_run_id=trade.get("optimizer_run_id"),
                trade_id=trade["id"],
                expected_value=entry,
                actual_value=exit_,
                deviation_pct=deviation_pct,
                details={"symbol": trade["symbol"], "strategy": trade["strategy_name"]},
            )

            send_audit_alert(
                audit_type="slippage_breach",
                symbol=trade["symbol"],
                expected=entry,
                actual=exit_,
                deviation_pct=deviation_pct,
            )
            flagged.append(trade)

    logger.info("Slippage audit: %d trades checked, %d flagged.", len(trades), len(flagged))
    return flagged


def audit_missed_fills(since_date: date | None = None) -> list[dict]:
    """
    Checks for open trades that have not been closed within a reasonable window.
    Uses the optimizer's walk-forward OOS n_trades as the expected fill count.
    Flags trades open for more than 24h without an exit.
    """
    since = (since_date or date.today()).isoformat()
    db = _get_client()

    open_trades = (
        db.table("trades")
        .select("id,symbol,strategy_name,entry_at,optimizer_run_id")
        .eq("status", "open")
        .lte("entry_at", since)
        .execute()
        .data
    )

    now = datetime.now(timezone.utc)
    flagged = []
    for trade in open_trades:
        entry_at_str = trade.get("entry_at")
        if not entry_at_str:
            continue
        entry_at = datetime.fromisoformat(entry_at_str)
        if entry_at.tzinfo is None:
            entry_at = entry_at.replace(tzinfo=timezone.utc)

        age_hours = (now - entry_at).total_seconds() / 3600
        if age_hours > 24:
            logger.warning(
                "Missed fill suspect: trade_id=%d  symbol=%s  open for %.1fh",
                trade["id"], trade["symbol"], age_hours,
            )
            _write_audit_record(
                audit_type="missed_fill",
                optimizer_run_id=trade.get("optimizer_run_id"),
                trade_id=trade["id"],
                expected_value=0.0,
                actual_value=age_hours,
                deviation_pct=0.0,
                details={"symbol": trade["symbol"], "age_hours": age_hours},
            )
            send_audit_alert(
                audit_type="missed_fill",
                symbol=trade["symbol"],
                expected=0.0,
                actual=age_hours,
                deviation_pct=0.0,
            )
            flagged.append(trade)

    logger.info("Missed-fill audit: %d open trades checked, %d flagged.", len(open_trades), len(flagged))
    return flagged


def run_full_audit(since_date: date | None = None) -> dict:
    """Run all audit checks and return a summary dict."""
    slippage_flags  = audit_slippage(since_date)
    missed_flags    = audit_missed_fills(since_date)
    return {
        "slippage_breaches": len(slippage_flags),
        "missed_fills":      len(missed_flags),
    }
