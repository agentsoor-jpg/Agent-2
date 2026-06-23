"""Metrics — counters, histograms, and gauges for system observability.

Thread-safe in-memory metrics with optional Redis persistence.
"""

import os
import time
import json
import threading
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__) if False else None  # lazy

try:
    import redis as redis_lib
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
METRICS_KEY = "aios:metrics"
FLUSH_INTERVAL = float(os.getenv("METRICS_FLUSH_INTERVAL", "10"))


class MetricsCollector:
    """Thread-safe metrics collector with counters, histograms, and gauges."""

    def __init__(self, use_redis: bool = True) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, float] = defaultdict(float)
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, list[float]] = defaultdict(list)
        self._redis: Any = None
        if use_redis and HAS_REDIS:
            try:
                self._redis = redis_lib.from_url(REDIS_URL, decode_responses=True)
                self._redis.ping()
            except Exception:
                self._redis = None

    def increment(self, name: str, value: float = 1, tags: dict | None = None) -> None:
        """Increment a counter."""
        key = self._tag_key(name, tags)
        with self._lock:
            self._counters[key] += value

    def gauge(self, name: str, value: float, tags: dict | None = None) -> None:
        """Set a gauge value."""
        key = self._tag_key(name, tags)
        with self._lock:
            self._gauges[key] = value

    def histogram(self, name: str, value: float, tags: dict | None = None) -> None:
        """Record a histogram value (e.g., latency)."""
        key = self._tag_key(name, tags)
        with self._lock:
            self._histograms[key].append(value)
            # Keep last 1000 values
            if len(self._histograms[key]) > 1000:
                self._histograms[key] = self._histograms[key][-1000:]

    def record_task(self, agent_id: str, success: bool, duration_s: float) -> None:
        """Record a completed task."""
        self.increment("tasks.total", tags={"agent": agent_id})
        if success:
            self.increment("tasks.success", tags={"agent": agent_id})
        else:
            self.increment("tasks.failed", tags={"agent": agent_id})
        self.histogram("tasks.duration", duration_s, tags={"agent": agent_id})

    def record_error(self, component: str, error: str) -> None:
        """Record an error."""
        self.increment("errors.total", tags={"component": component, "error": error})

    def get_counters(self) -> dict[str, float]:
        with self._lock:
            return dict(self._counters)

    def get_gauges(self) -> dict[str, float]:
        with self._lock:
            return dict(self._gauges)

    def get_histograms(self) -> dict[str, dict[str, float]]:
        with self._lock:
            result = {}
            for key, values in self._histograms.items():
                if not values:
                    continue
                result[key] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values),
                    "p50": self._percentile(values, 50),
                    "p95": self._percentile(values, 95),
                    "p99": self._percentile(values, 99),
                }
            return result

    def get_report(self) -> dict[str, Any]:
        """Get a full metrics report."""
        return {
            "counters": self.get_counters(),
            "gauges": self.get_gauges(),
            "histograms": self.get_histograms(),
            "timestamp": time.time(),
        }

    def flush_to_redis(self) -> bool:
        """Persist metrics to Redis."""
        if self._redis is None:
            return False
        try:
            self._redis.set(METRICS_KEY, json.dumps(self.get_report()))
            return True
        except Exception:
            return False

    def reset(self) -> None:
        """Reset all metrics."""
        with self._lock:
            self._counters.clear()
            self._gauges.clear()
            self._histograms.clear()

    @staticmethod
    def _tag_key(name: str, tags: dict | None = None) -> str:
        if not tags:
            return name
        tag_str = ",".join(f"{k}={v}" for k, v in sorted(tags.items()))
        return f"{name}{{{tag_str}}}"

    @staticmethod
    def _percentile(values: list[float], p: float) -> float:
        if not values:
            return 0
        sorted_vals = sorted(values)
        idx = int(len(sorted_vals) * p / 100)
        if idx >= len(sorted_vals):
            idx = len(sorted_vals) - 1
        return sorted_vals[idx]


metrics = MetricsCollector()
