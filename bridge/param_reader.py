"""
Reads the currently active optimizer run from Supabase.
Shared by both the JSON writer and NinjaScript generator.
"""
import logging

from optimizer.db_writer import get_active_run

logger = logging.getLogger(__name__)


def load_active_params() -> dict:
    """
    Returns the active optimizer run row.
    Raises RuntimeError if no active run exists.
    """
    run = get_active_run()
    if run is None:
        raise RuntimeError(
            "No active optimizer run found in Supabase. "
            "Run the Sunday Optimizer at least once before using the bridge."
        )
    logger.info(
        "Loaded active run: id=%s  strategy=%s  score=%.4f",
        run["id"], run["strategy_name"], run["score"],
    )
    return run
