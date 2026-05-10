"""
Vectorbt-based backtester.
Scores each strategy run as: profit_factor × (1 - max_drawdown).
Returns a BacktestResult dataclass.
"""
import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import vectorbt as vbt

from optimizer.config import MIN_TRADES

logger = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    score: float            # primary optimization target
    profit_factor: float
    max_drawdown: float     # expressed as positive fraction, e.g. 0.15 = 15%
    sharpe_ratio: float
    n_trades: int
    returns: pd.Series = field(default_factory=pd.Series, repr=False)


_FAILED = BacktestResult(
    score=-1.0,
    profit_factor=0.0,
    max_drawdown=1.0,
    sharpe_ratio=-99.0,
    n_trades=0,
)


def run_backtest(
    df: pd.DataFrame,
    entries: pd.Series,
    exits: pd.Series,
    init_cash: float = 10_000.0,
    fees: float = 0.001,        # 0.1% round-trip
) -> BacktestResult:
    """
    Run a vectorbt portfolio simulation.
    Handles edge cases: empty signals, all-NaN, insufficient trades.
    """
    try:
        # Align signals to df index
        entries = entries.reindex(df.index, fill_value=False).fillna(False).astype(bool)
        exits   = exits.reindex(df.index, fill_value=False).fillna(False).astype(bool)

        if entries.sum() == 0:
            return _FAILED

        portfolio = vbt.Portfolio.from_signals(
            close=df["close"],
            entries=entries,
            exits=exits,
            init_cash=init_cash,
            fees=fees,
            freq="D",
        )

        stats = portfolio.stats()
        n_trades = int(stats.get("Total Trades", 0))
        if n_trades < MIN_TRADES:
            return _FAILED

        max_dd = abs(float(stats.get("Max Drawdown [%]", 100.0)) / 100.0)
        sharpe = float(stats.get("Sharpe Ratio", 0.0) or 0.0)

        # Profit factor: sum of winning PnL / abs sum of losing PnL
        trades_df = portfolio.trades.records_readable
        if trades_df.empty:
            return _FAILED

        wins  = trades_df.loc[trades_df["PnL"] > 0, "PnL"].sum()
        losses = abs(trades_df.loc[trades_df["PnL"] < 0, "PnL"].sum())
        profit_factor = wins / losses if losses > 0 else (1.0 if wins > 0 else 0.0)

        score = profit_factor * (1.0 - max_dd)

        returns = portfolio.returns()

        return BacktestResult(
            score=float(score),
            profit_factor=float(profit_factor),
            max_drawdown=float(max_dd),
            sharpe_ratio=float(sharpe),
            n_trades=n_trades,
            returns=returns,
        )

    except Exception as exc:
        logger.debug("Backtest failed: %s", exc)
        return _FAILED


def run_backtest_multi_symbol(
    symbol_dfs: dict[str, pd.DataFrame],
    symbol_entries: dict[str, pd.Series],
    symbol_exits: dict[str, pd.Series],
    init_cash: float = 10_000.0,
    fees: float = 0.001,
) -> BacktestResult:
    """
    Average backtest results across multiple symbols for a single parameter set.
    """
    results = []
    for symbol, df in symbol_dfs.items():
        if symbol not in symbol_entries:
            continue
        r = run_backtest(
            df,
            symbol_entries[symbol],
            symbol_exits[symbol],
            init_cash=init_cash,
            fees=fees,
        )
        results.append(r)

    if not results or all(r.n_trades == 0 for r in results):
        return _FAILED

    valid = [r for r in results if r.n_trades >= MIN_TRADES]
    if not valid:
        return _FAILED

    avg_score         = float(np.mean([r.score for r in valid]))
    avg_pf            = float(np.mean([r.profit_factor for r in valid]))
    avg_dd            = float(np.mean([r.max_drawdown for r in valid]))
    avg_sharpe        = float(np.mean([r.sharpe_ratio for r in valid]))
    total_trades      = sum(r.n_trades for r in valid)

    return BacktestResult(
        score=avg_score,
        profit_factor=avg_pf,
        max_drawdown=avg_dd,
        sharpe_ratio=avg_sharpe,
        n_trades=total_trades,
    )
