"""
Writes the winning optimizer run to Supabase `optimizer_runs` table.
The DB trigger `trg_single_active_run` automatically deactivates previous rows.
"""
import logging

from supabase import create_client, Client

from optimizer.config import SUPABASE_KEY, SUPABASE_URL, SYMBOLS, LOOKBACK_DAYS, OPTUNA_N_TRIALS
from optimizer.walk_forward import WalkForwardResult

logger = logging.getLogger(__name__)

_client: Client | None = None


def _get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _client


def write_winning_run(winner: WalkForwardResult) -> int:
    """
    Inserts the winning run into optimizer_runs and returns the new row id.
    Raises on DB errors — let the caller decide retry logic.
    """
    trial = winner.trial

    payload = {
        "strategy_name":      trial.strategy_name,
        "parameters":         trial.parameters,
        "score":              round(trial.score, 6),
        "profit_factor":      round(trial.profit_factor, 6),
        "max_drawdown":       round(trial.max_drawdown, 6),
        "sharpe_ratio":       round(trial.sharpe_ratio, 6),
        "n_trades":           trial.n_trades,
        "symbols":            SYMBOLS,
        "lookback_days":      LOOKBACK_DAYS,
        "n_trials":           OPTUNA_N_TRIALS,
        "walk_forward_score": round(winner.oos_score, 6),
        "is_active":          True,
        "metadata": {
            "oos_profit_factor": round(winner.oos_profit_factor, 6),
            "oos_max_drawdown":  round(winner.oos_max_drawdown, 6),
            "oos_n_trades":      winner.oos_n_trades,
        },
    }

    db = _get_client()
    response = db.table("optimizer_runs").insert(payload).execute()

    if not response.data:
        raise RuntimeError(f"Supabase insert returned no data: {response}")

    run_id = response.data[0]["id"]
    logger.info("Wrote optimizer run id=%d  strategy=%s  score=%.4f  oos_score=%.4f",
                run_id, trial.strategy_name, trial.score, winner.oos_score)
    return run_id


def get_active_run() -> dict | None:
    """Fetch the currently active optimizer run (used by trader and bridge)."""
    db = _get_client()
    response = (
        db.table("optimizer_runs")
        .select("*")
        .eq("is_active", True)
        .order("run_at", desc=True)
        .limit(1)
        .execute()
    )
    return response.data[0] if response.data else None
