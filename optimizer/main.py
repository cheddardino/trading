"""
Entry point for the Sunday Optimizer.
Orchestrates: fetch → optimize → walk-forward → write to Supabase.
Invoked by Railway cron every Sunday.
"""
import logging
import sys
import time

import structlog

from optimizer.config import SYMBOLS, LOOKBACK_DAYS, OPTUNA_N_TRIALS, WALK_FORWARD_TOP_N
from optimizer.data_fetcher import fetch_bars
from optimizer.db_writer import write_winning_run
from optimizer.optuna_runner import run_optimization
from optimizer.walk_forward import validate_candidates

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ]
)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def run() -> None:
    start = time.time()
    logger.info("=== Sunday Optimizer START ===")
    logger.info("Symbols: %s | Lookback: %d days | Trials: %d | Top-N WF: %d",
                SYMBOLS, LOOKBACK_DAYS, OPTUNA_N_TRIALS, WALK_FORWARD_TOP_N)

    # 1. Fetch data
    logger.info("Step 1/4: Fetching OHLCV data from Alpaca...")
    symbol_dfs = fetch_bars()
    if not symbol_dfs:
        logger.error("No data fetched — aborting optimizer run.")
        sys.exit(1)
    logger.info("Fetched data for %d symbols.", len(symbol_dfs))

    # 2. Run Optuna across all 5 strategies
    logger.info("Step 2/4: Running Optuna optimization (%d trials × 5 strategies)...", OPTUNA_N_TRIALS)
    all_trials = run_optimization(symbol_dfs)
    if not all_trials:
        logger.error("Optimization produced no valid trials — aborting.")
        sys.exit(1)
    logger.info("Best in-sample: strategy=%s  score=%.4f",
                all_trials[0].strategy_name, all_trials[0].score)

    # 3. Walk-forward validate top-N candidates
    logger.info("Step 3/4: Walk-forward validation on top %d candidates...", WALK_FORWARD_TOP_N)
    wf_results = validate_candidates(all_trials, symbol_dfs)
    if not wf_results:
        logger.error("Walk-forward produced no results — aborting.")
        sys.exit(1)
    winner = wf_results[0]
    logger.info("Winner (OOS): strategy=%s  oos_score=%.4f  is_score=%.4f",
                winner.trial.strategy_name, winner.oos_score, winner.trial.score)
    logger.info("Winner params: %s", winner.trial.parameters)

    # 4. Write to Supabase
    logger.info("Step 4/4: Writing winning run to Supabase...")
    run_id = write_winning_run(winner)
    logger.info("Optimizer run complete — run_id=%d  elapsed=%.1fs", run_id, time.time() - start)


if __name__ == "__main__":
    run()
