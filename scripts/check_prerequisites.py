#!/usr/bin/env python3
"""
Check system prerequisites for RAGFlow Docker deployment.

Verifies hardware resources, Docker installation, and kernel parameters
without starting any services.

Usage:
    python scripts/check_prerequisites.py
    python scripts/check_prerequisites.py --disk-path /data
    python scripts/check_prerequisites.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.environment.prerequisites import run_all_checks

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
        "--disk-path",
        type=str,
        default="/",
        help="Filesystem path to check for available disk space (default: /)",
    )
    args = parser.parse_args()

    logger.info("Checking system prerequisites for RAGFlow deployment...")
    report = run_all_checks(disk_path=args.disk_path)
    print()
    print(report.summary())

    if not report.all_passed:
        print()
        for r in report.failed:
            if r.fixable:
                print(f"To fix '{r.name}', run:")
                print(f"  {r.fix_command}")
                print()
        return 1

    print("\nAll prerequisites met. Ready to deploy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
