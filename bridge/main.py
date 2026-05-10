"""Entry point for the NinjaScript Parameter Bridge."""
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def run() -> None:
    from bridge.ninjascript_generator import generate_all
    paths = generate_all()
    logger.info("Bridge output:")
    for kind, path in paths.items():
        logger.info("  %-12s %s", kind + ":", path)


if __name__ == "__main__":
    run()
