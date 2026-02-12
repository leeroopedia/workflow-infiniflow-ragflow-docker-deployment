#!/usr/bin/env python3
"""
Deploy RAGFlow using Docker Compose.

Orchestrates the full deployment workflow:
1. Verify system prerequisites
2. Validate environment configuration
3. Start infrastructure services
4. Wait for services to become healthy
5. Verify the deployment

Usage:
    python scripts/deploy.py --compose-dir /path/to/ragflow/docker
    python scripts/deploy.py --compose-dir ./docker --doc-engine infinity --device gpu
    python scripts/deploy.py --help
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.environment.prerequisites import run_all_checks
from src.environment.config import load_env_file, env_config_from_dict, validate_config
from src.services.compose import start_services, get_service_status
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
        "--doc-engine",
        choices=["elasticsearch", "infinity", "oceanbase", "opensearch", "seekdb"],
        default=None,
        help="Override DOC_ENGINE from .env file",
    )
    parser.add_argument(
        "--device",
        choices=["cpu", "gpu"],
        default=None,
        help="Override DEVICE from .env file",
    )
    parser.add_argument(
        "--skip-prereqs",
        action="store_true",
        help="Skip system prerequisite checks",
    )
    parser.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip post-deployment health checks",
    )
    parser.add_argument(
        "--health-retries",
        type=int,
        default=30,
        help="Number of health check retries (default: 30)",
    )
    parser.add_argument(
        "--health-delay",
        type=int,
        default=10,
        help="Seconds between health check retries (default: 10)",
    )
    args = parser.parse_args()

    compose_dir = args.compose_dir.resolve()
    compose_file = compose_dir / args.compose_file
    env_file = compose_dir / ".env"

    # --- Step 1: Verify Prerequisites ---
    if not args.skip_prereqs:
        logger.info("Step 1/5: Verifying system prerequisites...")
        report = run_all_checks()
        print(report.summary())
        if not report.all_passed:
            logger.error("Prerequisites not met. Fix the issues above and retry.")
            for r in report.failed:
                if r.fixable:
                    logger.info("Suggested fix for %s: %s", r.name, r.fix_command)
            return 1
    else:
        logger.info("Step 1/5: Skipping prerequisite checks (--skip-prereqs)")

    # --- Step 2: Validate Configuration ---
    logger.info("Step 2/5: Validating environment configuration...")
    if not compose_file.exists():
        logger.error("Docker Compose file not found: %s", compose_file)
        return 1

    if env_file.exists():
        env_vars = load_env_file(env_file)
        if args.doc_engine:
            env_vars["DOC_ENGINE"] = args.doc_engine
        if args.device:
            env_vars["DEVICE"] = args.device
        config = env_config_from_dict(env_vars)
    else:
        logger.warning("No .env file found at %s, using defaults", env_file)
        config = env_config_from_dict({})

    validation = validate_config(config)
    print(validation.summary())
    if not validation.valid:
        logger.error("Configuration validation failed.")
        return 1

    # --- Step 3: Start Services ---
    logger.info("Step 3/5: Starting Docker Compose services...")
    profiles = [config.doc_engine, config.device]
    result = start_services(
        compose_file=compose_file,
        env_file=env_file if env_file.exists() else None,
        project_dir=compose_dir,
        profiles=profiles,
    )
    if not result.success:
        logger.error("Failed to start services:\n%s", result.stderr)
        return 1
    logger.info("Docker Compose services started.")

    # --- Step 4: Wait for Services ---
    logger.info("Step 4/5: Checking service status...")
    status = get_service_status(
        compose_file=compose_file,
        env_file=env_file if env_file.exists() else None,
        project_dir=compose_dir,
    )
    if status.stdout:
        print(status.stdout)

    # --- Step 5: Health Checks ---
    if not args.skip_health_check:
        logger.info("Step 5/5: Running deployment health checks...")
        api_url = f"http://localhost:{config.svr_http_port}"
        web_url = f"http://localhost:{config.svr_web_http_port}"

        for attempt in range(1, args.health_retries + 1):
            health = run_all_health_checks(
                ragflow_api_url=api_url,
                web_ui_url=web_url,
                es_host="localhost",
                es_port=config.es_port,
                es_password=config.elastic_password,
                minio_host="localhost",
                minio_port=config.minio_port,
            )
            if health.all_healthy:
                print(health.summary())
                logger.info("Deployment is healthy!")
                return 0
            if attempt < args.health_retries:
                logger.info(
                    "Attempt %d/%d: Services not ready yet (%s). Retrying...",
                    attempt,
                    args.health_retries,
                    ", ".join(health.unhealthy_services),
                )
                time.sleep(args.health_delay)

        print(health.summary())
        logger.error("Deployment health checks failed after %d attempts.", args.health_retries)
        return 1
    else:
        logger.info("Step 5/5: Skipping health checks (--skip-health-check)")

    logger.info("Deployment complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
