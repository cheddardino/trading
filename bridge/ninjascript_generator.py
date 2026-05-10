"""
Generates a filled NinjaScript .cs file from the active optimizer run.
Uses Jinja2 to render templates/strategy.cs.j2.
"""
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from bridge.param_reader import load_active_params

logger = logging.getLogger(__name__)

TEMPLATE_DIR  = Path(__file__).parent.parent / "templates"
OUTPUT_DIR    = Path(os.getenv("BRIDGE_OUTPUT_DIR", "/tmp/trading_bridge"))
TEMPLATE_FILE = "strategy.cs.j2"


def _infer_param_types(parameters: dict) -> dict[str, str]:
    """Map Python param values to C# type strings for the NinjaScript template."""
    type_map = {}
    for key, value in parameters.items():
        if isinstance(value, bool):
            type_map[key] = "bool"
        elif isinstance(value, int):
            type_map[key] = "int"
        elif isinstance(value, float):
            type_map[key] = "double"
        else:
            type_map[key] = "string"
    return type_map


def _to_class_name(strategy_name: str) -> str:
    """vwap_reversion → VwapReversionStrategy"""
    parts = strategy_name.split("_")
    return "".join(p.capitalize() for p in parts) + "Strategy"


def generate_ninjascript() -> Path:
    """Renders the NinjaScript template and writes a .cs file. Returns the output path."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    run = load_active_params()
    strategy_name = run["strategy_name"]
    parameters    = run["parameters"]
    class_name    = _to_class_name(strategy_name)
    param_types   = _infer_param_types(parameters)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template(TEMPLATE_FILE)

    rendered = template.render(
        strategy_name=strategy_name,
        class_name=class_name,
        parameters=parameters,
        param_types=param_types,
        run_id=run["id"],
        walk_forward_score=run.get("walk_forward_score", "N/A"),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )

    out_path = OUTPUT_DIR / f"{class_name}.cs"
    out_path.write_text(rendered)
    logger.info("Generated NinjaScript: %s", out_path)
    return out_path


def generate_all() -> dict[str, Path]:
    """Convenience function: generate both JSON and NinjaScript in one call."""
    from bridge.json_writer import write_parameters_json
    json_path = write_parameters_json()
    cs_path   = generate_ninjascript()
    return {"json": json_path, "ninjascript": cs_path}
