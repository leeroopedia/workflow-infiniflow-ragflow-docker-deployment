"""
Environment configuration management for RAGFlow Docker deployment.

Handles reading, validating, and generating the .env file and
service_conf.yaml used by Docker Compose.
"""

import logging
import os
import re
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)

# Supported document engines
VALID_DOC_ENGINES = {"elasticsearch", "infinity", "oceanbase", "opensearch", "seekdb"}

# Supported device modes
VALID_DEVICES = {"cpu", "gpu"}

# Default passwords that must be changed for production
DEFAULT_INSECURE_PASSWORDS = {"infini_rag_flow", "infini_rag_flow_OS_01"}


@dataclass
class EnvConfig:
    """Represents the RAGFlow deployment environment configuration."""

    # Core settings
    doc_engine: str = "elasticsearch"
    device: str = "cpu"
    ragflow_image: str = "infiniflow/ragflow:v0.24.0"

    # Ports
    svr_http_port: int = 9380
    svr_web_http_port: int = 80
    svr_web_https_port: int = 443

    # Elasticsearch
    es_host: str = "es01"
    es_port: int = 1200
    elastic_password: str = "infini_rag_flow"
    stack_version: str = "8.11.3"

    # MySQL
    mysql_host: str = "mysql"
    mysql_port: int = 3306
    mysql_password: str = "infini_rag_flow"
    mysql_dbname: str = "rag_flow"

    # MinIO
    minio_host: str = "minio"
    minio_port: int = 9000
    minio_console_port: int = 9001
    minio_user: str = "rag_flow"
    minio_password: str = "infini_rag_flow"

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = "infini_rag_flow"

    # Performance
    doc_bulk_size: int = 4
    embedding_batch_size: int = 16

    # Extra
    timezone: str = "UTC"
    register_enabled: bool = True

    @property
    def passwords(self) -> dict[str, str]:
        """Return all configured passwords for security auditing."""
        return {
            "elastic_password": self.elastic_password,
            "mysql_password": self.mysql_password,
            "minio_password": self.minio_password,
            "redis_password": self.redis_password,
        }


@dataclass
class ConfigValidationResult:
    """Result of configuration validation."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return len(self.errors) == 0

    def summary(self) -> str:
        lines = []
        if self.errors:
            lines.append("Errors:")
            for e in self.errors:
                lines.append(f"  - {e}")
        if self.warnings:
            lines.append("Warnings:")
            for w in self.warnings:
                lines.append(f"  - {w}")
        if not self.errors and not self.warnings:
            lines.append("Configuration is valid.")
        return "\n".join(lines)


def validate_config(config: EnvConfig) -> ConfigValidationResult:
    """Validate an EnvConfig for correctness and security.

    Args:
        config: The environment configuration to validate.

    Returns:
        ConfigValidationResult with any errors or warnings found.
    """
    result = ConfigValidationResult()

    if config.doc_engine not in VALID_DOC_ENGINES:
        result.errors.append(
            f"Invalid DOC_ENGINE '{config.doc_engine}'. Must be one of: {', '.join(sorted(VALID_DOC_ENGINES))}"
        )

    if config.device not in VALID_DEVICES:
        result.errors.append(f"Invalid DEVICE '{config.device}'. Must be one of: {', '.join(sorted(VALID_DEVICES))}")

    for name, password in config.passwords.items():
        if password in DEFAULT_INSECURE_PASSWORDS:
            result.warnings.append(
                f"'{name}' uses the default password. Change it for production deployments."
            )

    port_fields = {
        "svr_http_port": config.svr_http_port,
        "es_port": config.es_port,
        "mysql_port": config.mysql_port,
        "minio_port": config.minio_port,
        "redis_port": config.redis_port,
    }
    for name, port in port_fields.items():
        if not (1 <= port <= 65535):
            result.errors.append(f"Invalid port for '{name}': {port}")

    return result


def generate_secure_password(length: int = 32) -> str:
    """Generate a cryptographically secure random password.

    Args:
        length: Number of hex characters in the password.

    Returns:
        A random hex string.
    """
    return secrets.token_hex(length // 2)


def load_env_file(env_path: Path) -> dict[str, str]:
    """Parse a Docker .env file into a dictionary.

    Args:
        env_path: Path to the .env file.

    Returns:
        Dictionary of variable name to value.
    """
    env_vars: dict[str, str] = {}
    if not env_path.exists():
        logger.warning("Env file not found: %s", env_path)
        return env_vars

    with open(env_path) as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # Handle VAR=${VAR:-default} patterns
            match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
            if match:
                key, value = match.group(1), match.group(2)
                # Strip surrounding quotes
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                    value = value[1:-1]
                env_vars[key] = value

    logger.info("Loaded %d variables from %s", len(env_vars), env_path)
    return env_vars


def env_config_from_dict(env_vars: dict[str, str]) -> EnvConfig:
    """Create an EnvConfig from a dictionary of environment variables.

    Args:
        env_vars: Dictionary from load_env_file or os.environ.

    Returns:
        Populated EnvConfig instance.
    """
    def _resolve(value: str) -> str:
        """Resolve ${VAR:-default} patterns to the default value."""
        match = re.match(r"\$\{[^:]+:-([^}]+)\}", value)
        return match.group(1) if match else value

    return EnvConfig(
        doc_engine=_resolve(env_vars.get("DOC_ENGINE", "elasticsearch")),
        device=_resolve(env_vars.get("DEVICE", "cpu")),
        ragflow_image=env_vars.get("RAGFLOW_IMAGE", "infiniflow/ragflow:v0.24.0"),
        svr_http_port=int(env_vars.get("SVR_HTTP_PORT", "9380")),
        svr_web_http_port=int(env_vars.get("SVR_WEB_HTTP_PORT", "80")),
        svr_web_https_port=int(env_vars.get("SVR_WEB_HTTPS_PORT", "443")),
        es_host=env_vars.get("ES_HOST", "es01"),
        es_port=int(env_vars.get("ES_PORT", "1200")),
        elastic_password=env_vars.get("ELASTIC_PASSWORD", "infini_rag_flow"),
        stack_version=env_vars.get("STACK_VERSION", "8.11.3"),
        mysql_host=env_vars.get("MYSQL_HOST", "mysql"),
        mysql_port=int(env_vars.get("MYSQL_PORT", "3306")),
        mysql_password=env_vars.get("MYSQL_PASSWORD", "infini_rag_flow"),
        mysql_dbname=env_vars.get("MYSQL_DBNAME", "rag_flow"),
        minio_host=env_vars.get("MINIO_HOST", "minio"),
        minio_port=int(env_vars.get("MINIO_PORT", "9000")),
        minio_console_port=int(env_vars.get("MINIO_CONSOLE_PORT", "9001")),
        minio_user=env_vars.get("MINIO_USER", "rag_flow"),
        minio_password=env_vars.get("MINIO_PASSWORD", "infini_rag_flow"),
        redis_host=env_vars.get("REDIS_HOST", "redis"),
        redis_port=int(env_vars.get("REDIS_PORT", "6379")),
        redis_password=env_vars.get("REDIS_PASSWORD", "infini_rag_flow"),
        doc_bulk_size=int(_resolve(env_vars.get("DOC_BULK_SIZE", "4"))),
        embedding_batch_size=int(_resolve(env_vars.get("EMBEDDING_BATCH_SIZE", "16"))),
        timezone=env_vars.get("TZ", "UTC"),
        register_enabled=env_vars.get("REGISTER_ENABLED", "1") == "1",
    )


def render_service_conf(config: EnvConfig) -> str:
    """Render a service_conf.yaml from the given configuration.

    This generates the configuration file that RAGFlow reads at startup,
    equivalent to what entrypoint.sh produces from the template.

    Args:
        config: The deployment configuration.

    Returns:
        YAML string for service_conf.yaml.
    """
    conf: dict[str, Any] = {
        "ragflow": {
            "host": "0.0.0.0",
            "http_port": config.svr_http_port,
        },
        "mysql": {
            "name": config.mysql_dbname,
            "user": "root",
            "password": config.mysql_password,
            "host": config.mysql_host,
            "port": config.mysql_port,
            "max_connections": 900,
            "stale_timeout": 300,
        },
        "minio": {
            "user": config.minio_user,
            "password": config.minio_password,
            "host": f"{config.minio_host}:9000",
        },
        "redis": {
            "db": 1,
            "password": config.redis_password,
            "host": f"{config.redis_host}:6379",
        },
    }

    # Add document engine config
    if config.doc_engine == "elasticsearch":
        conf["es"] = {
            "hosts": f"http://{config.es_host}:9200",
            "username": "elastic",
            "password": config.elastic_password,
        }
    elif config.doc_engine == "infinity":
        conf["infinity"] = {
            "uri": f"infinity:23817",
            "db_name": "default_db",
        }

    return yaml.dump(conf, default_flow_style=False, sort_keys=False)
