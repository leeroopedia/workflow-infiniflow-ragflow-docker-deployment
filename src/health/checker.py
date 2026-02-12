"""
Health check utilities for verifying RAGFlow deployment status.

Checks individual service health (MySQL, Elasticsearch, Redis, MinIO)
and the RAGFlow application server itself.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

import requests

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10


@dataclass
class HealthCheckResult:
    """Result of a single health check."""

    service: str
    healthy: bool
    status_code: Optional[int] = None
    response_body: Optional[str] = None
    error: Optional[str] = None
    elapsed_ms: float = 0.0


@dataclass
class DeploymentHealth:
    """Aggregated health status of the entire deployment."""

    results: list[HealthCheckResult] = field(default_factory=list)

    @property
    def all_healthy(self) -> bool:
        return all(r.healthy for r in self.results)

    @property
    def unhealthy_services(self) -> list[str]:
        return [r.service for r in self.results if not r.healthy]

    def summary(self) -> str:
        lines = ["Deployment Health Check", "=" * 40]
        for r in self.results:
            status = "HEALTHY" if r.healthy else "UNHEALTHY"
            line = f"  [{status}] {r.service}"
            if r.elapsed_ms > 0:
                line += f" ({r.elapsed_ms:.0f}ms)"
            if r.error:
                line += f" - {r.error}"
            lines.append(line)
        overall = "HEALTHY" if self.all_healthy else "UNHEALTHY"
        lines.append(f"\nOverall: {overall}")
        return "\n".join(lines)


def check_ragflow_health(base_url: str, timeout: int = DEFAULT_TIMEOUT) -> HealthCheckResult:
    """Check the RAGFlow /healthz endpoint.

    This endpoint returns component-level health for MySQL, Redis,
    document engine, and object storage.

    Args:
        base_url: RAGFlow server URL (e.g. http://localhost:9380).
        timeout: Request timeout in seconds.

    Returns:
        HealthCheckResult with the server's health status.
    """
    url = f"{base_url.rstrip('/')}/healthz"
    try:
        resp = requests.get(url, timeout=timeout)
        return HealthCheckResult(
            service="ragflow-server",
            healthy=resp.status_code == 200,
            status_code=resp.status_code,
            response_body=resp.text[:500],
            elapsed_ms=resp.elapsed.total_seconds() * 1000,
        )
    except requests.RequestException as e:
        return HealthCheckResult(
            service="ragflow-server",
            healthy=False,
            error=str(e),
        )


def check_ragflow_ping(base_url: str, timeout: int = DEFAULT_TIMEOUT) -> HealthCheckResult:
    """Check the RAGFlow /ping endpoint (returns 'pong').

    Args:
        base_url: RAGFlow server URL.
        timeout: Request timeout in seconds.

    Returns:
        HealthCheckResult for the ping endpoint.
    """
    url = f"{base_url.rstrip('/')}/ping"
    try:
        resp = requests.get(url, timeout=timeout)
        return HealthCheckResult(
            service="ragflow-ping",
            healthy=resp.status_code == 200,
            status_code=resp.status_code,
            response_body=resp.text[:200],
            elapsed_ms=resp.elapsed.total_seconds() * 1000,
        )
    except requests.RequestException as e:
        return HealthCheckResult(
            service="ragflow-ping",
            healthy=False,
            error=str(e),
        )


def check_elasticsearch(host: str = "localhost", port: int = 1200, password: str = "", timeout: int = DEFAULT_TIMEOUT) -> HealthCheckResult:
    """Check Elasticsearch cluster health.

    Args:
        host: Elasticsearch host.
        port: Elasticsearch port (mapped from container 9200).
        password: Elastic user password.
        timeout: Request timeout in seconds.

    Returns:
        HealthCheckResult for Elasticsearch.
    """
    url = f"http://{host}:{port}/_cluster/health"
    auth = ("elastic", password) if password else None
    try:
        resp = requests.get(url, auth=auth, timeout=timeout)
        return HealthCheckResult(
            service="elasticsearch",
            healthy=resp.status_code == 200,
            status_code=resp.status_code,
            response_body=resp.text[:500],
            elapsed_ms=resp.elapsed.total_seconds() * 1000,
        )
    except requests.RequestException as e:
        return HealthCheckResult(
            service="elasticsearch",
            healthy=False,
            error=str(e),
        )


def check_minio(host: str = "localhost", port: int = 9000, timeout: int = DEFAULT_TIMEOUT) -> HealthCheckResult:
    """Check MinIO health endpoint.

    Args:
        host: MinIO host.
        port: MinIO API port.
        timeout: Request timeout in seconds.

    Returns:
        HealthCheckResult for MinIO.
    """
    url = f"http://{host}:{port}/minio/health/live"
    try:
        resp = requests.get(url, timeout=timeout)
        return HealthCheckResult(
            service="minio",
            healthy=resp.status_code == 200,
            status_code=resp.status_code,
            elapsed_ms=resp.elapsed.total_seconds() * 1000,
        )
    except requests.RequestException as e:
        return HealthCheckResult(
            service="minio",
            healthy=False,
            error=str(e),
        )


def check_web_ui(base_url: str, timeout: int = DEFAULT_TIMEOUT) -> HealthCheckResult:
    """Check that the RAGFlow web UI is accessible.

    Args:
        base_url: Web UI URL (e.g. http://localhost:80).
        timeout: Request timeout in seconds.

    Returns:
        HealthCheckResult for the web UI.
    """
    try:
        resp = requests.get(base_url, timeout=timeout, allow_redirects=True)
        return HealthCheckResult(
            service="web-ui",
            healthy=resp.status_code == 200,
            status_code=resp.status_code,
            elapsed_ms=resp.elapsed.total_seconds() * 1000,
        )
    except requests.RequestException as e:
        return HealthCheckResult(
            service="web-ui",
            healthy=False,
            error=str(e),
        )


def run_all_health_checks(
    ragflow_api_url: str = "http://localhost:9380",
    web_ui_url: str = "http://localhost:80",
    es_host: str = "localhost",
    es_port: int = 1200,
    es_password: str = "",
    minio_host: str = "localhost",
    minio_port: int = 9000,
    timeout: int = DEFAULT_TIMEOUT,
) -> DeploymentHealth:
    """Run all health checks against a RAGFlow deployment.

    Args:
        ragflow_api_url: RAGFlow API server URL.
        web_ui_url: RAGFlow web UI URL.
        es_host: Elasticsearch host.
        es_port: Elasticsearch port.
        es_password: Elasticsearch password.
        minio_host: MinIO host.
        minio_port: MinIO API port.
        timeout: Request timeout in seconds.

    Returns:
        DeploymentHealth with results from all checks.
    """
    health = DeploymentHealth()

    checks = [
        lambda: check_ragflow_health(ragflow_api_url, timeout),
        lambda: check_ragflow_ping(ragflow_api_url, timeout),
        lambda: check_elasticsearch(es_host, es_port, es_password, timeout),
        lambda: check_minio(minio_host, minio_port, timeout),
        lambda: check_web_ui(web_ui_url, timeout),
    ]

    for check_fn in checks:
        result = check_fn()
        health.results.append(result)
        level = logging.INFO if result.healthy else logging.WARNING
        logger.log(level, "[%s] %s", "OK" if result.healthy else "FAIL", result.service)

    return health
