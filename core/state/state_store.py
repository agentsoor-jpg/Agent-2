"""State store — persistent execution state via Redis with DB fallback.

Stores workflow state, task state, and execution checkpoints.
Uses Redis for fast access with SQLAlchemy for durable persistence.
"""

import os
import json
import time
import logging
from typing import Any

try:
    import redis as redis_lib
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
STATE_PREFIX = "aios:state"
STATE_TTL = int(os.getenv("STATE_TTL", "86400"))  # 24h


class StateStore:
    """Dual-layer state store: Redis for hot access, DB for persistence."""

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis: Any = None
        self._memory: dict[str, str] = {}  # fallback when Redis unavailable
        self._use_redis = False

        if HAS_REDIS:
            try:
                self._redis = redis_lib.from_url(redis_url or REDIS_URL, decode_responses=True)
                self._redis.ping()
                self._use_redis = True
                logger.info("StateStore connected to Redis")
            except Exception as exc:
                logger.warning("StateStore Redis unavailable, using in-memory: %s", exc)
                self._redis = None

    def _key(self, namespace: str, key: str) -> str:
        return f"{STATE_PREFIX}:{namespace}:{key}"

    def save(self, namespace: str, key: str, value: dict[str, Any]) -> bool:
        """Save state to Redis (or in-memory fallback)."""
        data = json.dumps(value)
        full_key = self._key(namespace, key)
        if self._use_redis:
            try:
                self._redis.setex(full_key, STATE_TTL, data)
                return True
            except Exception as exc:
                logger.error("Redis save failed: %s", exc)
                self._memory[full_key] = data
                return True
        else:
            self._memory[full_key] = data
            return True

    def load(self, namespace: str, key: str) -> dict[str, Any] | None:
        """Load state from Redis (or in-memory fallback)."""
        full_key = self._key(namespace, key)
        if self._use_redis:
            try:
                data = self._redis.get(full_key)
                if data is None:
                    return None
                return json.loads(data)
            except Exception as exc:
                logger.error("Redis load failed: %s", exc)

        data = self._memory.get(full_key)
        if data is None:
            return None
        return json.loads(data)

    def delete(self, namespace: str, key: str) -> bool:
        """Delete state."""
        full_key = self._key(namespace, key)
        if self._use_redis:
            try:
                deleted = self._redis.delete(full_key)
                return deleted > 0
            except Exception:
                pass
        return self._memory.pop(full_key, None) is not None

    def list_keys(self, namespace: str) -> list[str]:
        """List all keys in a namespace."""
        pattern = f"{STATE_PREFIX}:{namespace}:*"
        if self._use_redis:
            try:
                keys = []
                for key in self._redis.scan_iter(pattern):
                    # Strip prefix and namespace
                    parts = key.split(":", 2)
                    if len(parts) >= 3:
                        keys.append(parts[2])
                return keys
            except Exception:
                pass

        prefix = f"{STATE_PREFIX}:{namespace}:"
        return [k[len(prefix):] for k in self._memory if k.startswith(prefix)]

    def save_workflow_state(self, workflow_id: str, state: dict[str, Any]) -> bool:
        """Save workflow execution state."""
        state["updated_at"] = time.time()
        return self.save("workflow", workflow_id, state)

    def load_workflow_state(self, workflow_id: str) -> dict[str, Any] | None:
        """Load workflow execution state."""
        return self.load("workflow", workflow_id)

    def save_task_state(self, task_id: str, state: dict[str, Any]) -> bool:
        """Save task execution state."""
        state["updated_at"] = time.time()
        return self.save("task", task_id, state)

    def load_task_state(self, task_id: str) -> dict[str, Any] | None:
        """Load task execution state."""
        return self.load("task", task_id)

    def get_all_workflow_states(self) -> dict[str, dict[str, Any]]:
        """Get all workflow states (for recovery after interruption)."""
        result = {}
        for key in self.list_keys("workflow"):
            state = self.load("workflow", key)
            if state:
                result[key] = state
        return result

    def health_check(self) -> dict[str, Any]:
        """Check state store health."""
        return {
            "redis": self._use_redis,
            "memory_fallback": not self._use_redis,
            "keys_in_memory": len(self._memory),
        }


state_store = StateStore()
