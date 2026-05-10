"""
Telegram notification sender.
Sends daily EOD summary and Sunday optimizer results.
Uses python-telegram-bot in simple HTTP-post mode (no polling needed).
"""
import logging
import os
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID",   "")
API_BASE  = f"https://api.telegram.org/bot{BOT_TOKEN}"


def _send(text: str, parse_mode: str = "Markdown") -> bool:
    """Low-level POST to Telegram sendMessage. Returns True on success."""
    if not BOT_TOKEN or not CHAT_ID:
        logger.warning("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set — skipping notification.")
        return False
    try:
        resp = httpx.post(
            f"{API_BASE}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text, "parse_mode": parse_mode},
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Telegram send failed: %s", exc)
        return False


def send_eod_summary(
    date_str: str,
    total_trades: int,
    winning_trades: int,
    total_pnl: float,
    starting_equity: float,
    ending_equity: float,
    strategy_name: str,
) -> bool:
    """Send the daily end-of-day summary."""
    win_rate  = (winning_trades / total_trades * 100) if total_trades else 0.0
    pnl_pct   = (ending_equity - starting_equity) / starting_equity * 100 if starting_equity else 0.0
    direction = "📈" if total_pnl >= 0 else "📉"

    text = (
        f"*EOD Summary — {date_str}* {direction}\n"
        f"Strategy: `{strategy_name}`\n"
        f"Trades: {total_trades}  |  Wins: {winning_trades}  |  Win rate: {win_rate:.1f}%\n"
        f"PnL: `{'%+.2f' % total_pnl}` ({pnl_pct:+.2f}%)\n"
        f"Equity: `{starting_equity:.2f}` → `{ending_equity:.2f}`"
    )
    return _send(text)


def send_optimizer_summary(
    run_id: int,
    strategy_name: str,
    score: float,
    walk_forward_score: float,
    profit_factor: float,
    max_drawdown: float,
    n_trades: int,
    parameters: dict,
) -> bool:
    """Send Sunday optimizer results."""
    params_str = "\n".join(f"  `{k}`: {v}" for k, v in parameters.items())
    text = (
        f"*🤖 Sunday Optimizer Complete — Run #{run_id}*\n"
        f"Winner: `{strategy_name}`\n"
        f"IS Score: `{score:.4f}`  |  OOS Score: `{walk_forward_score:.4f}`\n"
        f"Profit Factor: `{profit_factor:.2f}`  |  Max DD: `{max_drawdown*100:.1f}%`\n"
        f"Backtest Trades: {n_trades}\n"
        f"Parameters:\n{params_str}"
    )
    return _send(text)


def send_audit_alert(
    audit_type: str,
    symbol: str,
    expected: float,
    actual: float,
    deviation_pct: float,
) -> bool:
    """Send an audit breach alert."""
    text = (
        f"*⚠️ Audit Alert: {audit_type}*\n"
        f"Symbol: `{symbol}`\n"
        f"Expected: `{expected:.6f}`\n"
        f"Actual: `{actual:.6f}`\n"
        f"Deviation: `{deviation_pct:.4f}%`"
    )
    return _send(text)


def send_plain(message: str) -> bool:
    """Send arbitrary plain text."""
    return _send(message, parse_mode="")
