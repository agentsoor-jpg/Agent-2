"""
Watchdog — sidecar service that monitors agent health via real HTTP checks.
Independent of the orchestrator; does not affect coordination logic.
"""
import asyncio
import time
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

HEALTH_TIMEOUT = float(os.getenv("WATCHDOG_HEALTH_TIMEOUT", "5")) if (os := __import__("os")) else 5.0
MAX_RESTARTS = 3
RESTART_DELAY = 10


class Watchdog:
    """Monitors agent health via real HTTP GET requests to /health endpoints."""

    def __init__(self, event_bus: Any = None) -> None:
        self.agents: dict[str, dict[str, Any]] = {}
        self.event_bus = event_bus
        self.heartbeat_interval = 5
        self._running = False

    def register_agent(self, agent_id: str, endpoint: str) -> None:
        """Register an agent for monitoring."""
        self.agents[agent_id] = {
            "endpoint": endpoint,
            "last_heartbeat": time.time(),
            "status": "healthy",
            "restart_count": 0,
            "consecutive_failures": 0,
        }
        logger.info("Watchdog registered agent '%s' at %s", agent_id, endpoint)

    async def monitor_loop(self) -> None:
        """Continuous monitoring loop — call via asyncio.create_task()."""
        self._running = True
        while self._running:
            for agent_id, info in list(self.agents.items()):
                is_alive = await self._check_health(info["endpoint"])

                if is_alive:
                    info["status"] = "healthy"
                    info["consecutive_failures"] = 0
                else:
                    info["consecutive_failures"] += 1
                    if info["consecutive_failures"] >= 2:
                        info["status"] = "failing"
                        await self._handle_failure(agent_id)

                info["last_heartbeat"] = time.time()

            await asyncio.sleep(self.heartbeat_interval)

    async def stop(self) -> None:
        """Stop the monitoring loop."""
        self._running = False

    async def _check_health(self, endpoint: str) -> bool:
        """Check agent health via real HTTP GET to /health."""
        try:
            async with httpx.AsyncClient(timeout=HEALTH_TIMEOUT) as client:
                resp = await client.get(f"{endpoint}/health")
                return resp.status_code < 500
        except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPError):
            return False
        except Exception:
            return False

    async def _handle_failure(self, agent_id: str) -> None:
        """Handle an agent failure — increment restart count and emit event."""
        info = self.agents.get(agent_id, {})
        info["restart_count"] = info.get("restart_count", 0) + 1

        logger.warning(
            "Agent '%s' failing (restart_count=%d, consecutive_failures=%d)",
            agent_id,
            info["restart_count"],
            info.get("consecutive_failures", 0),
        )

        if self.event_bus:
            try:
                if hasattr(self.event_bus, "publish"):
                    result = self.event_bus.publish(
                        "agent:failed",
                        {
                            "agent_id": agent_id,
                            "endpoint": info.get("endpoint", ""),
                            "restart_count": info["restart_count"],
                            "timestamp": time.time(),
                        },
                    )
                    if asyncio.iscoroutine(result):
                        await result
            except Exception:
                logger.exception("Failed to publish agent:failed event")

    def get_status(self) -> dict[str, str]:
        """Report status of all monitored agents."""
        return {
            agent_id: info["status"]
            for agent_id, info in self.agents.items()
        }

    def get_detailed_status(self) -> dict[str, dict[str, Any]]:
        """Detailed status report including restart counts and endpoints."""
        return {
            agent_id: {
                "status": info["status"],
                "endpoint": info["endpoint"],
                "restart_count": info["restart_count"],
                "consecutive_failures": info.get("consecutive_failures", 0),
                "last_heartbeat": info["last_heartbeat"],
            }
            for agent_id, info in self.agents.items()
        }


watchdog = Watchdog()
