"""Centralized config loaded from environment variables."""
import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(f"Required environment variable '{key}' is not set.")
    return val


ALPACA_API_KEY     = _require("ALPACA_API_KEY")
ALPACA_SECRET_KEY  = _require("ALPACA_SECRET_KEY")
ALPACA_BASE_URL    = os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets")
ALPACA_DATA_URL    = os.getenv("ALPACA_DATA_URL", "https://data.alpaca.markets")

SUPABASE_URL       = _require("SUPABASE_URL")
SUPABASE_KEY       = _require("SUPABASE_SERVICE_KEY")

OPTUNA_N_TRIALS    = int(os.getenv("OPTUNA_N_TRIALS", "300"))
OPTUNA_N_JOBS      = int(os.getenv("OPTUNA_N_JOBS", "4"))
LOOKBACK_DAYS      = int(os.getenv("LOOKBACK_DAYS", "60"))

SYMBOLS            = [s.strip() for s in os.getenv("SYMBOLS", "SPY,QQQ,IWM").split(",")]

WALK_FORWARD_TOP_N = 20          # run walk-forward only on top-N candidates
WALK_FORWARD_TRAIN = 0.7         # 70% train / 30% test split
MIN_TRADES         = 10          # discard trials with fewer trades than this
