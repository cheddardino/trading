"""
Builds and sends the daily EOD summary and Sunday optimizer report.
Called by Railway cron or directly from the trading engine.
"""
import logging
from datetime import date, datetime, timezone

from supabase import create_client, Client

from optimizer.config import SUPABASE_URL, SUPABASE_KEY
from monitor.telegram_bot import send_eod_summary, send_optimizer_summary
from monitor.audit import run_full_audit
from trader.alpaca_client import get_equity

logger = logging.getLogger(__name__)

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client


def send_daily_eod() -> None:
    """
    Query today's trades from Supabase, compute stats, send Telegram summary.
    Also runs the full audit.
    """
    today = date.today().isoformat()
    db = _get_client()

    trades = (
        db.table("trades")
        .select("pnl,status,strategy_name")
        .eq("status", "closed")
        .gte("exit_at", today)
        .execute()
        .data
    )

    total_trades   = len(trades)
    winning_trades = sum(1 for t in trades if float(t.get("pnl") or 0) > 0)
    total_pnl      = sum(float(t.get("pnl") or 0) for t in trades)
    strategy_name  = trades[0]["strategy_name"] if trades else "N/A"

    # Equity snapshot (live from Alpaca)
    try:
        ending_equity = get_equity()
    except Exception:
        ending_equity = 0.0

    # Starting equity is approximated as ending_equity minus today's PnL
    starting_equity = ending_equity - total_pnl

    logger.info("EOD summary: trades=%d  pnl=%.2f  equity=%.2f", total_trades, total_pnl, ending_equity)

    send_eod_summary(
        date_str=today,
        total_trades=total_trades,
        winning_trades=winning_trades,
        total_pnl=total_pnl,
        starting_equity=starting_equity,
        ending_equity=ending_equity,
        strategy_name=strategy_name,
    )

    # Run audit after sending summary
    audit_result = run_full_audit()
    if audit_result["slippage_breaches"] or audit_result["missed_fills"]:
        logger.warning("Audit issues found: %s", audit_result)


def send_sunday_optimizer_report() -> None:
    """
    Reads the latest optimizer run from Supabase and sends a Telegram summary.
    Called after the optimizer writes its result.
    """
    db = _get_client()
    row = (
        db.table("optimizer_runs")
        .select("*")
        .eq("is_active", True)
        .order("run_at", desc=True)
        .limit(1)
        .execute()
        .data
    )
    if not row:
        logger.warning("No active optimizer run found — skipping Sunday report.")
        return

    run = row[0]
    send_optimizer_summary(
        run_id=run["id"],
        strategy_name=run["strategy_name"],
        score=float(run["score"]),
        walk_forward_score=float(run.get("walk_forward_score") or 0),
        profit_factor=float(run.get("profit_factor") or 0),
        max_drawdown=float(run.get("max_drawdown") or 0),
        n_trades=int(run.get("n_trades") or 0),
        parameters=run["parameters"],
    )
    logger.info("Sunday optimizer report sent.")
