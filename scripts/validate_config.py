#!/usr/bin/env python3
"""
Validate RAGFlow Docker deployment configuration.

Parses the .env file and checks for configuration errors and
security issues (like default passwords) without starting services.

Usage:
    python scripts/validate_config.py --env-file /path/to/ragflow/docker/.env
    python scripts/validate_config.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.environment.config import (
    load_env_file,
    env_config_from_dict,
    validate_config,
    render_service_conf,
)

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
        "--env-file",
        type=Path,
        required=True,
        help="Path to the RAGFlow docker/.env file",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="Display the parsed configuration values",
    )
    parser.add_argument(
        "--render-service-conf",
        action="store_true",
        help="Render and display the generated service_conf.yaml",
    )
    args = parser.parse_args()

    if not args.env_file.exists():
        logger.error("Env file not found: %s", args.env_file)
        return 1

    logger.info("Loading configuration from %s", args.env_file)
    env_vars = load_env_file(args.env_file)
    config = env_config_from_dict(env_vars)

    if args.show_config:
        print("\nParsed Configuration:")
        print("=" * 40)
        print(f"  DOC_ENGINE:        {config.doc_engine}")
        print(f"  DEVICE:            {config.device}")
        print(f"  RAGFLOW_IMAGE:     {config.ragflow_image}")
        print(f"  SVR_HTTP_PORT:     {config.svr_http_port}")
        print(f"  ES_HOST:           {config.es_host}:{config.es_port}")
        print(f"  MYSQL_HOST:        {config.mysql_host}:{config.mysql_port}")
        print(f"  MINIO_HOST:        {config.minio_host}:{config.minio_port}")
        print(f"  REDIS_HOST:        {config.redis_host}:{config.redis_port}")
        print(f"  TIMEZONE:          {config.timezone}")
        print(f"  REGISTER_ENABLED:  {config.register_enabled}")
        print()

    validation = validate_config(config)
    print("Validation Results:")
    print("=" * 40)
    print(validation.summary())

    if args.render_service_conf:
        print("\nGenerated service_conf.yaml:")
        print("=" * 40)
        print(render_service_conf(config))

    return 0 if validation.valid else 1


if __name__ == "__main__":
    sys.exit(main())
