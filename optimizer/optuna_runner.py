"""
Optuna optimization loop.
Runs OPTUNA_N_TRIALS trials per strategy with median pruning.
Returns a sorted list of TrialRecord across all strategies.
"""
import logging
from dataclasses import dataclass

import optuna
from optuna.pruners import MedianPruner
from optuna.samplers import TPESampler

from optimizer.backtester import BacktestResult, run_backtest_multi_symbol
from optimizer.config import OPTUNA_N_JOBS, OPTUNA_N_TRIALS
from optimizer.strategies import STRATEGIES, suggest_params

logger = logging.getLogger(__name__)

# Suppress Optuna's verbose per-trial logging
optuna.logging.set_verbosity(optuna.logging.WARNING)


@dataclass
class TrialRecord:
    strategy_name: str
    parameters: dict
    score: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    n_trades: int


def _make_objective(strategy_name: str, symbol_dfs: dict):
    """Closure that binds a strategy name and symbol data to an Optuna objective."""
    fn = STRATEGIES[strategy_name]

    def objective(trial: optuna.Trial) -> float:
        params = suggest_params(trial, strategy_name)

        symbol_entries = {}
        symbol_exits   = {}
        for symbol, df in symbol_dfs.items():
            try:
                entries, exits = fn(df, params)
                symbol_entries[symbol] = entries
                symbol_exits[symbol]   = exits
            except Exception as exc:
                logger.debug("Signal generation failed for %s/%s: %s", symbol, strategy_name, exc)
                return -1.0

        result: BacktestResult = run_backtest_multi_symbol(symbol_dfs, symbol_entries, symbol_exits)

        # Report intermediate value for pruning (using score as the metric)
        trial.report(result.score, step=0)
        if trial.should_prune():
            raise optuna.TrialPruned()

        return result.score

    return objective


def run_optimization(symbol_dfs: dict) -> list[TrialRecord]:
    """
    Run Optuna over all 5 strategies. Returns all completed trials sorted descending by score.
    """
    all_records: list[TrialRecord] = []

    for strategy_name in STRATEGIES:
        logger.info("Optimizing strategy: %s (%d trials)", strategy_name, OPTUNA_N_TRIALS)

        study = optuna.create_study(
            direction="maximize",
            sampler=TPESampler(seed=42, n_startup_trials=30),
            pruner=MedianPruner(n_startup_trials=20, n_warmup_steps=0, interval_steps=1),
            study_name=strategy_name,
        )

        objective = _make_objective(strategy_name, symbol_dfs)

        study.optimize(
            objective,
            n_trials=OPTUNA_N_TRIALS,
            n_jobs=OPTUNA_N_JOBS,
            catch=(Exception,),
            show_progress_bar=False,
        )

        completed = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
        logger.info("  %s: %d/%d trials completed, best score=%.4f",
                    strategy_name, len(completed), OPTUNA_N_TRIALS,
                    study.best_value if completed else -1.0)

        # Reconstruct full BacktestResult for the best params of each trial
        fn = STRATEGIES[strategy_name]
        for trial in sorted(completed, key=lambda t: t.value or -1.0, reverse=True):
            params = trial.params
            symbol_entries, symbol_exits = {}, {}
            for symbol, df in symbol_dfs.items():
                try:
                    entries, exits = fn(df, params)
                    symbol_entries[symbol] = entries
                    symbol_exits[symbol]   = exits
                except Exception:
                    pass

            from optimizer.backtester import run_backtest_multi_symbol as rb
            result = rb(symbol_dfs, symbol_entries, symbol_exits)

            all_records.append(TrialRecord(
                strategy_name=strategy_name,
                parameters=params,
                score=result.score,
                profit_factor=result.profit_factor,
                max_drawdown=result.max_drawdown,
                sharpe_ratio=result.sharpe_ratio,
                n_trades=result.n_trades,
            ))

    all_records.sort(key=lambda r: r.score, reverse=True)
    logger.info("Total trials across all strategies: %d", len(all_records))
    return all_records
