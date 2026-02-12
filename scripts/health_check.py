#!/usr/bin/env python3
"""
Check the health of a running RAGFlow deployment.

Probes the RAGFlow API, Elasticsearch, MinIO, and web UI
to verify all components are operational.

Usage:
    python scripts/health_check.py
    python scripts/health_check.py --api-url http://myhost:9380
    python scripts/health_check.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.health.checker import run_all_health_checks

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
        "--api-url",
        type=str,
        default="http://localhost:9380",
        help="RAGFlow API server URL (default: http://localhost:9380)",
    )
    parser.add_argument(
        "--web-url",
        type=str,
        default="http://localhost:80",
        help="RAGFlow web UI URL (default: http://localhost:80)",
    )
    parser.add_argument(
        "--es-host",
        type=str,
        default="localhost",
        help="Elasticsearch host (default: localhost)",
    )
    parser.add_argument(
        "--es-port",
        type=int,
        default=1200,
        help="Elasticsearch port (default: 1200)",
    )
    parser.add_argument(
        "--es-password",
        type=str,
        default="",
        help="Elasticsearch password (default: empty)",
    )
    parser.add_argument(
        "--minio-host",
        type=str,
        default="localhost",
        help="MinIO host (default: localhost)",
    )
    parser.add_argument(
        "--minio-port",
        type=int,
        default=9000,
        help="MinIO API port (default: 9000)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="Request timeout in seconds (default: 10)",
    )
    args = parser.parse_args()

    logger.info("Running health checks against RAGFlow deployment...")
    health = run_all_health_checks(
        ragflow_api_url=args.api_url,
        web_ui_url=args.web_url,
        es_host=args.es_host,
        es_port=args.es_port,
        es_password=args.es_password,
        minio_host=args.minio_host,
        minio_port=args.minio_port,
        timeout=args.timeout,
    )

    print()
    print(health.summary())

    return 0 if health.all_healthy else 1


if __name__ == "__main__":
    sys.exit(main())
