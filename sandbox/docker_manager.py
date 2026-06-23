"""Docker manager — manage containers via Docker SDK or subprocess fallback.

Tries to use the Docker SDK (python-docker) first. If Docker is not available,
falls back to subprocess calls. If neither works, returns clear error states.
"""

import os
import json
import subprocess
import logging
from typing import Any

logger = logging.getLogger(__name__)

DOCKER_SOCKET = os.getenv("DOCKER_SOCKET", "/var/run/docker.sock")
DEFAULT_NETWORK = os.getenv("AGENT_NETWORK", "ai-engineering-os_default")

try:
    import docker
    HAS_DOCKER_SDK = True
except ImportError:
    HAS_DOCKER_SDK = False
    logger.warning("docker SDK not installed; falling back to subprocess")


def _docker_available() -> bool:
    """Check if Docker daemon is reachable."""
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=5,
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


class DockerManager:
    """Manages Docker containers for agent execution sandboxes."""

    def __init__(self) -> None:
        self._client = None
        self._use_sdk = HAS_DOCKER_SDK and _docker_available()
        if self._use_sdk:
            try:
                self._client = docker.from_env()
                self._client.ping()
                logger.info("Docker SDK connected")
            except Exception as exc:
                logger.warning("Docker SDK failed (%s), falling back to subprocess", exc)
                self._use_sdk = False
        self._available = _docker_available()

    @property
    def available(self) -> bool:
        """Whether Docker is available for container operations."""
        return self._available

    def list_containers(self, all_: bool = False) -> list[dict[str, Any]]:
        """List containers."""
        if not self._available:
            return []

        if self._use_sdk and self._client:
            containers = self._client.containers.list(all=all_)
            return [
                {
                    "id": c.short_id,
                    "name": c.name,
                    "status": c.status,
                    "image": c.attrs.get("Config", {}).get("Image", ""),
                    "ports": c.attrs.get("NetworkSettings", {}).get("Ports", {}),
                }
                for c in containers
            ]

        # subprocess fallback
        flag = "-a" if all_ else ""
        result = subprocess.run(
            ["docker", "ps", flag, "--format", "{{.ID}}|{{.Names}}|{{.Status}}|{{.Image}}"],
            capture_output=True,
            timeout=10,
        )
        if result.returncode != 0:
            return []
        containers = []
        for line in result.stdout.decode().strip().split("\n"):
            if not line.strip():
                continue
            parts = line.split("|")
            containers.append({
                "id": parts[0] if len(parts) > 0 else "",
                "name": parts[1] if len(parts) > 1 else "",
                "status": parts[2] if len(parts) > 2 else "",
                "image": parts[3] if len(parts) > 3 else "",
            })
        return containers

    def start_container(
        self,
        image: str,
        name: str,
        command: str | None = None,
        environment: dict[str, str] | None = None,
        ports: dict[str, int] | None = None,
        volumes: dict[str, str] | None = None,
        network: str | None = None,
    ) -> dict[str, Any]:
        """Start a new container."""
        if not self._available:
            return {
                "success": False,
                "error": "Docker is not available",
                "container_id": "",
            }

        if self._use_sdk and self._client:
            try:
                container = self._client.containers.run(
                    image=image,
                    name=name,
                    command=command,
                    environment=environment or {},
                    ports=ports or {},
                    volumes=volumes or {},
                    network=network or DEFAULT_NETWORK,
                    detach=True,
                )
                return {
                    "success": True,
                    "container_id": container.short_id,
                    "name": name,
                    "status": "running",
                }
            except Exception as exc:
                logger.error("Failed to start container via SDK: %s", exc)
                return {"success": False, "error": str(exc), "container_id": ""}

        # subprocess fallback
        args = ["docker", "run", "-d", "--name", name]
        if network:
            args.extend(["--network", network])
        for k, v in (environment or {}).items():
            args.extend(["-e", f"{k}={v}"])
        for host_port, container_port in (ports or {}).items():
            args.extend(["-p", f"{host_port}:{container_port}"])
        for host_path, container_path in (volumes or {}).items():
            args.extend(["-v", f"{host_path}:{container_path}"])
        args.append(image)
        if command:
            args.extend(command.split())

        result = subprocess.run(args, capture_output=True, timeout=30)
        if result.returncode != 0:
            return {"success": False, "error": result.stderr.decode().strip(), "container_id": ""}

        container_id = result.stdout.decode().strip()[:12]
        return {"success": True, "container_id": container_id, "name": name, "status": "running"}

    def stop_container(self, container_id_or_name: str, timeout: int = 10) -> dict[str, Any]:
        """Stop a running container."""
        if not self._available:
            return {"success": False, "error": "Docker is not available"}

        if self._use_sdk and self._client:
            try:
                container = self._client.containers.get(container_id_or_name)
                container.stop(timeout=timeout)
                return {"success": True, "container": container_id_or_name, "status": "stopped"}
            except Exception as exc:
                logger.error("Failed to stop container via SDK: %s", exc)
                # Fall through to subprocess

        result = subprocess.run(
            ["docker", "stop", container_id_or_name],
            capture_output=True,
            timeout=timeout + 5,
        )
        if result.returncode != 0:
            return {"success": False, "error": result.stderr.decode().strip()}
        return {"success": True, "container": container_id_or_name, "status": "stopped"}

    def remove_container(self, container_id_or_name: str, force: bool = False) -> dict[str, Any]:
        """Remove a container."""
        if not self._available:
            return {"success": False, "error": "Docker is not available"}

        if self._use_sdk and self._client:
            try:
                container = self._client.containers.get(container_id_or_name)
                container.remove(force=force)
                return {"success": True, "removed": container_id_or_name}
            except Exception as exc:
                logger.error("Failed to remove container via SDK: %s", exc)

        args = ["docker", "rm"]
        if force:
            args.append("-f")
        args.append(container_id_or_name)
        result = subprocess.run(args, capture_output=True, timeout=15)
        if result.returncode != 0:
            return {"success": False, "error": result.stderr.decode().strip()}
        return {"success": True, "removed": container_id_or_name}

    def get_container_status(self, container_id_or_name: str) -> dict[str, Any]:
        """Get the status of a container."""
        if not self._available:
            return {"success": False, "error": "Docker is not available", "status": "unavailable"}

        if self._use_sdk and self._client:
            try:
                container = self._client.containers.get(container_id_or_name)
                return {
                    "success": True,
                    "id": container.short_id,
                    "name": container.name,
                    "status": container.status,
                    "image": container.attrs.get("Config", {}).get("Image", ""),
                }
            except Exception:
                pass

        result = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Status}}", container_id_or_name],
            capture_output=True,
            timeout=10,
        )
        if result.returncode != 0:
            return {"success": False, "error": "Container not found", "status": "not_found"}
        return {"success": True, "status": result.stdout.decode().strip()}

    def get_logs(self, container_id_or_name: str, tail: int = 100) -> dict[str, Any]:
        """Get container logs."""
        if not self._available:
            return {"success": False, "error": "Docker is not available", "logs": ""}

        if self._use_sdk and self._client:
            try:
                container = self._client.containers.get(container_id_or_name)
                logs = container.logs(tail=tail).decode("utf-8", errors="replace")
                return {"success": True, "logs": logs}
            except Exception:
                pass

        result = subprocess.run(
            ["docker", "logs", "--tail", str(tail), container_id_or_name],
            capture_output=True,
            timeout=15,
        )
        if result.returncode != 0:
            return {"success": False, "error": result.stderr.decode().strip(), "logs": ""}
        return {"success": True, "logs": result.stdout.decode()}

    def health_check(self) -> dict[str, Any]:
        """Check Docker daemon health."""
        available = _docker_available()
        return {
            "available": available,
            "sdk": self._use_sdk,
            "socket": DOCKER_SOCKET,
        }


docker_manager = DockerManager()
