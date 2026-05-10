"""
Live Trading Engine.
Reads active strategy + parameters from Supabase at session start.
Generates signals using the same strategy functions as the optimizer.
Applies risk layer, then executes via Alpaca.
"""
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from optimizer.db_writer import get_active_run
from optimizer.strategies import STRATEGIES
from optimizer.data_fetcher import fetch_bars
from optimizer.config import SYMBOLS

from trader.alpaca_client import (
    get_equity,
    submit_market_order,
    get_open_positions,
    close_position,
    get_latest_trade_price,
)
from trader.risk_manager import (
    is_high_impact_news_imminent,
    is_daily_drawdown_breached,
    compute_position_size,
    compute_base_qty,
)
from trader.trade_logger import log_entry, log_exit, get_today_pnl

logger = logging.getLogger(__name__)


@dataclass
class SessionState:
    optimizer_run_id: int
    strategy_name: str
    parameters: dict
    starting_equity: float
    open_trade_ids: dict[str, int] = field(default_factory=dict)   # symbol → trade_id


def load_session_state() -> SessionState:
    """Load active strategy from Supabase and snapshot starting equity."""
    run = get_active_run()
    if run is None:
        raise RuntimeError("No active optimizer run. Run the Sunday Optimizer first.")
    equity = get_equity()
    logger.info(
        "Session start: strategy=%s  equity=%.2f  run_id=%d",
        run["strategy_name"], equity, run["id"],
    )
    return SessionState(
        optimizer_run_id=run["id"],
        strategy_name=run["strategy_name"],
        parameters=run["parameters"],
        starting_equity=equity,
    )


def process_signals(state: SessionState) -> None:
    """
    Single iteration: fetch latest bars → generate signals → apply risk → execute.
    Designed to be called repeatedly (e.g., on each bar close or on a schedule).
    """
    # ── Risk checks ────────────────────────────────────────────────────────────
    current_equity = get_equity()
    news_active     = is_high_impact_news_imminent()
    drawdown_active = is_daily_drawdown_breached(state.starting_equity, current_equity)

    if news_active:
        logger.warning("News filter active — position sizes halved.")
    if drawdown_active:
        logger.warning("Daily drawdown limit active — position sizes halved.")

    # ── Generate signals ────────────────────────────────────────────────────────
    fn = STRATEGIES.get(state.strategy_name)
    if fn is None:
        logger.error("Unknown strategy: %s", state.strategy_name)
        return

    symbol_dfs = fetch_bars(symbols=SYMBOLS, lookback_days=5)   # short lookback for live signals
    open_positions = get_open_positions()

    for symbol, df in symbol_dfs.items():
        if df.empty or len(df) < 2:
            continue

        try:
            entries, exits = fn(df, state.parameters)
        except Exception as exc:
            logger.error("Signal generation error for %s: %s", symbol, exc)
            continue

        latest_entry = bool(entries.iloc[-1]) if not entries.empty else False
        latest_exit  = bool(exits.iloc[-1])  if not exits.empty  else False

        in_position = symbol in open_positions

        # ── Exit logic ──────────────────────────────────────────────────────────
        if in_position and latest_exit:
            order = close_position(symbol)
            if order and symbol in state.open_trade_ids:
                exit_price = get_latest_trade_price(symbol)
                log_exit(
                    trade_id=state.open_trade_ids.pop(symbol),
                    exit_price=exit_price,
                    exit_order_id=str(order.id),
                )

        # ── Entry logic ─────────────────────────────────────────────────────────
        elif not in_position and latest_entry:
            base_qty = compute_base_qty(symbol, current_equity)
            qty, news_reduced, drawdown_reduced = compute_position_size(
                base_qty, news_active, drawdown_active
            )

            if qty <= 0:
                logger.info("Skipping %s — computed qty=0 after risk adjustments", symbol)
                continue

            try:
                order = submit_market_order(symbol, qty, "buy")
                entry_price = get_latest_trade_price(symbol)
                trade_id = log_entry(
                    alpaca_order_id=str(order.id),
                    optimizer_run_id=state.optimizer_run_id,
                    symbol=symbol,
                    strategy_name=state.strategy_name,
                    side="buy",
                    qty=qty,
                    entry_price=entry_price,
                    news_reduced=news_reduced,
                    drawdown_reduced=drawdown_reduced,
                    parameters_snapshot=state.parameters,
                    raw_order={"id": str(order.id), "status": str(order.status)},
                )
                state.open_trade_ids[symbol] = trade_id
            except Exception as exc:
                logger.error("Order submission failed for %s: %s", symbol, exc)


def run_trading_session(poll_interval_seconds: int = 60) -> None:
    """
    Main loop — loads session state once, polls for signals every poll_interval_seconds.
    Exits cleanly on KeyboardInterrupt.
    """
    import sys
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    logger.info("=== Live Trading Engine START ===")
    state = load_session_state()

    try:
        while True:
            logger.info("--- Signal scan at %s ---", datetime.now(timezone.utc).strftime("%H:%M:%S UTC"))
            process_signals(state)
            logger.info("Today PnL so far: %.2f", get_today_pnl())
            logger.info("Sleeping %ds...", poll_interval_seconds)
            time.sleep(poll_interval_seconds)
    except KeyboardInterrupt:
        logger.info("Trading session stopped by user.")
    except Exception as exc:
        logger.exception("Fatal error in trading engine: %s", exc)
        raise
