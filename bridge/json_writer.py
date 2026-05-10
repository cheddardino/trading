"""
Writes parameters.json to a watched directory so NT8 (or any other tool) can consume it.
"""
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from bridge.param_reader import load_active_params

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(os.getenv("BRIDGE_OUTPUT_DIR", "/tmp/trading_bridge"))


def write_parameters_json() -> Path:
    """Writes parameters.json and returns the output path."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    run = load_active_params()

    payload = {
        "generated_at":      datetime.now(timezone.utc).isoformat(),
        "optimizer_run_id":  run["id"],
        "strategy_name":     run["strategy_name"],
        "parameters":        run["parameters"],
        "score":             run["score"],
        "walk_forward_score": run.get("walk_forward_score"),
        "symbols":           run["symbols"],
    }

    out_path = OUTPUT_DIR / "parameters.json"
    out_path.write_text(json.dumps(payload, indent=2))
    logger.info("Wrote %s", out_path)
    return out_path
