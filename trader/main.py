"""Entry point for the Live Trading Engine."""
import os
from trader.engine import run_trading_session

if __name__ == "__main__":
    poll_seconds = int(os.getenv("POLL_INTERVAL_SECONDS", "60"))
    run_trading_session(poll_interval_seconds=poll_seconds)
