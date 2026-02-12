"""
Verify host system prerequisites for RAGFlow Docker deployment.

Checks hardware resources, Docker installation, kernel parameters,
and other system-level requirements before deployment begins.
"""

import logging
import os
import platform
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# Minimum requirements from RAGFlow documentation
MIN_CPU_CORES = 4
MIN_RAM_GB = 16
MIN_DISK_GB = 50
MIN_DOCKER_VERSION = (24, 0, 0)
MIN_COMPOSE_VERSION = (2, 26, 1)
MIN_VM_MAX_MAP_COUNT = 262144


@dataclass
class PrerequisiteResult:
    """Result of a single prerequisite check."""

    name: str
    passed: bool
    actual_value: str
    required_value: str
    message: str = ""
    fixable: bool = False
    fix_command: str = ""


@dataclass
class PrerequisiteReport:
    """Aggregated report of all prerequisite checks."""

    results: list[PrerequisiteResult] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def failed(self) -> list[PrerequisiteResult]:
        return [r for r in self.results if not r.passed]

    def summary(self) -> str:
        lines = ["Prerequisite Check Summary", "=" * 40]
        for r in self.results:
            status = "PASS" if r.passed else "FAIL"
            lines.append(f"  [{status}] {r.name}: {r.actual_value} (required: {r.required_value})")
            if r.message:
                lines.append(f"         {r.message}")
            if not r.passed and r.fixable:
                lines.append(f"         Fix: {r.fix_command}")
        passed = sum(1 for r in self.results if r.passed)
        lines.append(f"\n{passed}/{len(self.results)} checks passed.")
        return "\n".join(lines)


def _run_command(cmd: list[str], timeout: int = 10) -> Optional[str]:
    """Run a shell command and return stdout, or None on failure."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.stdout.strip() if result.returncode == 0 else None
    except (subprocess.SubprocessError, FileNotFoundError):
        return None


def _parse_version(version_str: str) -> tuple[int, ...]:
    """Extract version tuple from a version string like '24.0.7' or 'v2.26.1'."""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", version_str)
    if match:
        return tuple(int(x) for x in match.groups())
    return (0, 0, 0)


def check_cpu_cores() -> PrerequisiteResult:
    """Check that the host has sufficient CPU cores."""
    cores = os.cpu_count() or 0
    return PrerequisiteResult(
        name="CPU Cores",
        passed=cores >= MIN_CPU_CORES,
        actual_value=str(cores),
        required_value=f">= {MIN_CPU_CORES}",
    )


def check_ram() -> PrerequisiteResult:
    """Check that the host has sufficient RAM."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    gb = kb / (1024 * 1024)
                    return PrerequisiteResult(
                        name="RAM",
                        passed=gb >= MIN_RAM_GB,
                        actual_value=f"{gb:.1f} GB",
                        required_value=f">= {MIN_RAM_GB} GB",
                    )
    except (OSError, ValueError):
        pass
    return PrerequisiteResult(
        name="RAM",
        passed=False,
        actual_value="unknown",
        required_value=f">= {MIN_RAM_GB} GB",
        message="Could not read /proc/meminfo",
    )


def check_disk_space(path: str = "/") -> PrerequisiteResult:
    """Check available disk space at the given path."""
    try:
        usage = shutil.disk_usage(path)
        free_gb = usage.free / (1024**3)
        return PrerequisiteResult(
            name="Disk Space",
            passed=free_gb >= MIN_DISK_GB,
            actual_value=f"{free_gb:.1f} GB free",
            required_value=f">= {MIN_DISK_GB} GB free",
        )
    except OSError:
        return PrerequisiteResult(
            name="Disk Space",
            passed=False,
            actual_value="unknown",
            required_value=f">= {MIN_DISK_GB} GB free",
        )


def check_docker_version() -> PrerequisiteResult:
    """Check that Docker is installed and meets the minimum version."""
    output = _run_command(["docker", "--version"])
    if output is None:
        return PrerequisiteResult(
            name="Docker Version",
            passed=False,
            actual_value="not installed",
            required_value=f">= {'.'.join(map(str, MIN_DOCKER_VERSION))}",
            message="Install Docker: https://docs.docker.com/engine/install/",
        )
    version = _parse_version(output)
    min_str = ".".join(map(str, MIN_DOCKER_VERSION))
    return PrerequisiteResult(
        name="Docker Version",
        passed=version >= MIN_DOCKER_VERSION,
        actual_value=".".join(map(str, version)),
        required_value=f">= {min_str}",
    )


def check_docker_compose_version() -> PrerequisiteResult:
    """Check that Docker Compose v2 is installed and meets the minimum version."""
    output = _run_command(["docker", "compose", "version"])
    if output is None:
        return PrerequisiteResult(
            name="Docker Compose Version",
            passed=False,
            actual_value="not installed",
            required_value=f">= {'.'.join(map(str, MIN_COMPOSE_VERSION))}",
            message="Docker Compose v2 is required (bundled with Docker Desktop).",
        )
    version = _parse_version(output)
    min_str = ".".join(map(str, MIN_COMPOSE_VERSION))
    return PrerequisiteResult(
        name="Docker Compose Version",
        passed=version >= MIN_COMPOSE_VERSION,
        actual_value=".".join(map(str, version)),
        required_value=f">= {min_str}",
    )


def check_vm_max_map_count() -> PrerequisiteResult:
    """Check the vm.max_map_count kernel parameter (required for Elasticsearch)."""
    if platform.system() != "Linux":
        return PrerequisiteResult(
            name="vm.max_map_count",
            passed=True,
            actual_value="N/A (non-Linux)",
            required_value=f">= {MIN_VM_MAX_MAP_COUNT}",
            message="Docker Desktop manages this automatically on macOS/Windows.",
        )
    output = _run_command(["sysctl", "-n", "vm.max_map_count"])
    if output is None:
        return PrerequisiteResult(
            name="vm.max_map_count",
            passed=False,
            actual_value="unknown",
            required_value=f">= {MIN_VM_MAX_MAP_COUNT}",
            fixable=True,
            fix_command="sudo sysctl -w vm.max_map_count=262144",
        )
    try:
        value = int(output)
    except ValueError:
        value = 0
    return PrerequisiteResult(
        name="vm.max_map_count",
        passed=value >= MIN_VM_MAX_MAP_COUNT,
        actual_value=str(value),
        required_value=f">= {MIN_VM_MAX_MAP_COUNT}",
        fixable=True,
        fix_command=(
            "sudo sysctl -w vm.max_map_count=262144 && "
            "echo 'vm.max_map_count=262144' | sudo tee -a /etc/sysctl.conf"
        ),
    )


def run_all_checks(disk_path: str = "/") -> PrerequisiteReport:
    """Run all prerequisite checks and return a report.

    Args:
        disk_path: Filesystem path to check for available disk space.

    Returns:
        PrerequisiteReport with results from all checks.
    """
    report = PrerequisiteReport()

    checks = [
        check_cpu_cores,
        check_ram,
        lambda: check_disk_space(disk_path),
        check_docker_version,
        check_docker_compose_version,
        check_vm_max_map_count,
    ]

    for check_fn in checks:
        result = check_fn()
        report.results.append(result)
        level = logging.INFO if result.passed else logging.WARNING
        logger.log(level, "[%s] %s: %s", "PASS" if result.passed else "FAIL", result.name, result.actual_value)

    return report
