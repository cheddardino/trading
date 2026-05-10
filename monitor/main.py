"""
Entry point for the Monitor service.
Supports two modes:
  eod      — send daily end-of-day summary + audit (Railway cron: weekdays ~16:30 ET)
  sunday   — send Sunday optimizer report (Railway cron: Sunday evening)
"""
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "eod"

    if mode == "eod":
        logger.info("Running EOD summary...")
        from monitor.summary import send_daily_eod
        send_daily_eod()
    elif mode == "sunday":
        logger.info("Running Sunday optimizer report...")
        from monitor.summary import send_sunday_optimizer_report
        send_sunday_optimizer_report()
    else:
        logger.error("Unknown mode: %s. Use 'eod' or 'sunday'.", mode)
        sys.exit(1)


if __name__ == "__main__":
    main()
