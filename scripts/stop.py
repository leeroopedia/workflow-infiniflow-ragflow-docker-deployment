#!/usr/bin/env python3
"""
Stop a running RAGFlow Docker deployment.

Gracefully shuts down all Docker Compose services. Optionally
removes volumes to start fresh.

Usage:
    python scripts/stop.py --compose-dir /path/to/ragflow/docker
    python scripts/stop.py --compose-dir ./docker --remove-volumes
    python scripts/stop.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.services.compose import stop_services, get_service_status

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--compose-dir",
        type=Path,
        required=True,
        help="Path to the RAGFlow docker/ directory containing docker-compose.yml",
    )
    parser.add_argument(
        "--compose-file",
        type=str,
        default="docker-compose.yml",
        help="Docker Compose file name (default: docker-compose.yml)",
    )
    parser.add_argument(
        "--remove-volumes",
        action="store_true",
        help="Remove named volumes (WARNING: deletes all data)",
    )
    args = parser.parse_args()

    compose_dir = args.compose_dir.resolve()
    compose_file = compose_dir / args.compose_file
    env_file = compose_dir / ".env"

    if not compose_file.exists():
        logger.error("Docker Compose file not found: %s", compose_file)
        return 1

    if args.remove_volumes:
        logger.warning("Volume removal requested. All data will be deleted!")

    logger.info("Stopping RAGFlow services...")
    result = stop_services(
        compose_file=compose_file,
        env_file=env_file if env_file.exists() else None,
        project_dir=compose_dir,
        remove_volumes=args.remove_volumes,
    )

    if result.success:
        logger.info("All services stopped.")
    else:
        logger.error("Failed to stop services:\n%s", result.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
