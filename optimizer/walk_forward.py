"""
Walk-forward validation applied to the top-N Optuna candidates.
Splits each symbol's data into train/test, backtests on test segment only,
then re-ranks candidates by their out-of-sample score.
"""
import logging
from dataclasses import dataclass

import pandas as pd

from optimizer.backtester import BacktestResult, run_backtest_multi_symbol
from optimizer.config import WALK_FORWARD_TOP_N, WALK_FORWARD_TRAIN
from optimizer.optuna_runner import TrialRecord
from optimizer.strategies import STRATEGIES

logger = logging.getLogger(__name__)


@dataclass
class WalkForwardResult:
    trial: TrialRecord
    oos_score: float        # out-of-sample score (test window)
    oos_profit_factor: float
    oos_max_drawdown: float
    oos_n_trades: int


def _split_symbol_dfs(symbol_dfs: dict, train_ratio: float) -> tuple[dict, dict]:
    train_dfs, test_dfs = {}, {}
    for symbol, df in symbol_dfs.items():
        n = len(df)
        split = int(n * train_ratio)
        train_dfs[symbol] = df.iloc[:split]
        test_dfs[symbol]  = df.iloc[split:]
    return train_dfs, test_dfs


def validate_candidates(
    candidates: list[TrialRecord],
    symbol_dfs: dict,
    top_n: int | None = None,
) -> list[WalkForwardResult]:
    """
    Takes the top-N candidates from Optuna, runs them on the held-out test window,
    and returns results sorted by out-of-sample score descending.
    """
    top_n = top_n or WALK_FORWARD_TOP_N
    top_candidates = candidates[:top_n]

    _, test_dfs = _split_symbol_dfs(symbol_dfs, WALK_FORWARD_TRAIN)

    wf_results: list[WalkForwardResult] = []

    for i, trial in enumerate(top_candidates):
        fn = STRATEGIES[trial.strategy_name]
        symbol_entries, symbol_exits = {}, {}

        for symbol, df in test_dfs.items():
            if df.empty:
                continue
            try:
                entries, exits = fn(df, trial.parameters)
                symbol_entries[symbol] = entries
                symbol_exits[symbol]   = exits
            except Exception as exc:
                logger.debug("Walk-forward signal error %s/%s: %s", symbol, trial.strategy_name, exc)

        result: BacktestResult = run_backtest_multi_symbol(test_dfs, symbol_entries, symbol_exits)

        wf = WalkForwardResult(
            trial=trial,
            oos_score=result.score,
            oos_profit_factor=result.profit_factor,
            oos_max_drawdown=result.max_drawdown,
            oos_n_trades=result.n_trades,
        )
        wf_results.append(wf)
        logger.info(
            "  [%02d/%02d] %-20s oos_score=%.4f  pf=%.2f  dd=%.2f%%  trades=%d",
            i + 1, len(top_candidates),
            trial.strategy_name,
            wf.oos_score,
            wf.oos_profit_factor,
            wf.oos_max_drawdown * 100,
            wf.oos_n_trades,
        )

    wf_results.sort(key=lambda r: r.oos_score, reverse=True)
    return wf_results
