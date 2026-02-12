"""
Docker Compose service management for RAGFlow deployment.

Provides programmatic control over Docker Compose operations:
starting, stopping, and monitoring RAGFlow infrastructure services.
"""

import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ComposeResult:
    """Result of a Docker Compose operation."""

    success: bool
    command: str
    stdout: str = ""
    stderr: str = ""
    return_code: int = 0


def _run_compose(
    args: list[str],
    compose_file: Optional[Path] = None,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    timeout: int = 300,
) -> ComposeResult:
    """Execute a docker compose command.

    Args:
        args: Arguments to pass after 'docker compose'.
        compose_file: Path to docker-compose.yml.
        env_file: Path to .env file.
        project_dir: Working directory for the command.
        timeout: Command timeout in seconds.

    Returns:
        ComposeResult with command output.
    """
    cmd = ["docker", "compose"]
    if compose_file:
        cmd.extend(["-f", str(compose_file)])
    if env_file:
        cmd.extend(["--env-file", str(env_file)])
    cmd.extend(args)

    cmd_str = " ".join(cmd)
    logger.info("Running: %s", cmd_str)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(project_dir) if project_dir else None,
        )
        return ComposeResult(
            success=result.returncode == 0,
            command=cmd_str,
            stdout=result.stdout,
            stderr=result.stderr,
            return_code=result.returncode,
        )
    except subprocess.TimeoutExpired:
        return ComposeResult(
            success=False,
            command=cmd_str,
            stderr=f"Command timed out after {timeout}s",
            return_code=-1,
        )
    except FileNotFoundError:
        return ComposeResult(
            success=False,
            command=cmd_str,
            stderr="docker compose not found. Is Docker installed?",
            return_code=-1,
        )


def start_services(
    compose_file: Path,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    detach: bool = True,
    profiles: Optional[list[str]] = None,
    timeout: int = 300,
) -> ComposeResult:
    """Start RAGFlow services using Docker Compose.

    Args:
        compose_file: Path to the docker-compose.yml file.
        env_file: Path to the .env file.
        project_dir: Working directory (usually the docker/ directory).
        detach: Run in detached mode.
        profiles: Docker Compose profiles to activate (e.g. ['elasticsearch', 'cpu']).
        timeout: Command timeout in seconds.

    Returns:
        ComposeResult indicating success or failure.
    """
    args = ["up"]
    if detach:
        args.append("-d")
    if profiles:
        for profile in profiles:
            args.extend(["--profile", profile])
    return _run_compose(args, compose_file, env_file, project_dir, timeout)


def stop_services(
    compose_file: Path,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    remove_volumes: bool = False,
    timeout: int = 120,
) -> ComposeResult:
    """Stop RAGFlow services.

    Args:
        compose_file: Path to the docker-compose.yml file.
        env_file: Path to the .env file.
        project_dir: Working directory.
        remove_volumes: Also remove named volumes.
        timeout: Command timeout in seconds.

    Returns:
        ComposeResult indicating success or failure.
    """
    args = ["down"]
    if remove_volumes:
        args.append("-v")
    return _run_compose(args, compose_file, env_file, project_dir, timeout)


def get_service_status(
    compose_file: Path,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
) -> ComposeResult:
    """Get the status of RAGFlow Docker services.

    Args:
        compose_file: Path to the docker-compose.yml file.
        env_file: Path to the .env file.
        project_dir: Working directory.

    Returns:
        ComposeResult with service status in stdout.
    """
    return _run_compose(["ps", "--format", "table"], compose_file, env_file, project_dir)


def view_logs(
    compose_file: Path,
    service: Optional[str] = None,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    tail: int = 100,
    follow: bool = False,
) -> ComposeResult:
    """View logs from RAGFlow Docker services.

    Args:
        compose_file: Path to the docker-compose.yml file.
        service: Specific service name (e.g. 'ragflow-cpu', 'mysql'). None for all.
        env_file: Path to the .env file.
        project_dir: Working directory.
        tail: Number of lines to show from the end.
        follow: Follow log output (blocks until interrupted).

    Returns:
        ComposeResult with logs in stdout.
    """
    args = ["logs", f"--tail={tail}"]
    if follow:
        args.append("-f")
    if service:
        args.append(service)
    timeout = 600 if follow else 30
    return _run_compose(args, compose_file, env_file, project_dir, timeout)


def pull_images(
    compose_file: Path,
    env_file: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    timeout: int = 600,
) -> ComposeResult:
    """Pull the latest Docker images for all services.

    Args:
        compose_file: Path to the docker-compose.yml file.
        env_file: Path to the .env file.
        project_dir: Working directory.
        timeout: Command timeout in seconds.

    Returns:
        ComposeResult indicating success or failure.
    """
    return _run_compose(["pull"], compose_file, env_file, project_dir, timeout)
