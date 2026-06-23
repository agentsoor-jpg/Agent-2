"""Tracer — lightweight distributed tracing for request flows.

Provides span creation, nesting, and export to JSON for debugging.
No external dependency — stores traces in memory with optional Redis flush.
"""

import os
import time
import json
import uuid
import threading
from typing import Any

try:
    import redis as redis_lib
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
TRACE_KEY = "aios:traces"
MAX_TRACES = int(os.getenv("MAX_TRACES", "1000"))


class Span:
    """A single trace span with start/end timestamps and metadata."""

    def __init__(self, trace_id: str, span_id: str, name: str, parent_id: str | None = None):
        self.trace_id = trace_id
        self.span_id = span_id
        self.name = name
        self.parent_id = parent_id
        self.start_time = time.time()
        self.end_time: float | None = None
        self.tags: dict[str, Any] = {}
        self.events: list[dict[str, Any]] = []
        self.status = "ok"
        self.error: str | None = None

    def tag(self, key: str, value: Any) -> "Span":
        self.tags[key] = value
        return self

    def event(self, name: str, **kwargs: Any) -> "Span":
        self.events.append({
            "name": name,
            "timestamp": time.time(),
            "data": kwargs,
        })
        return self

    def finish(self, status: str = "ok", error: str | None = None) -> None:
        self.end_time = time.time()
        self.status = status
        if error:
            self.error = error
            self.status = "error"

    @property
    def duration_s(self) -> float:
        end = self.end_time or time.time()
        return round(end - self.start_time, 6)

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_s": self.duration_s,
            "tags": self.tags,
            "events": self.events,
            "status": self.status,
            "error": self.error,
        }


class Tracer:
    """Distributed tracer with span management and export."""

    def __init__(self, use_redis: bool = True) -> None:
        self._spans: dict[str, list[Span]] = {}
        self._lock = threading.Lock()
        self._redis: Any = None
        if use_redis and HAS_REDIS:
            try:
                self._redis = redis_lib.from_url(REDIS_URL, decode_responses=True)
                self._redis.ping()
            except Exception:
                self._redis = None

    def start_span(
        self,
        name: str,
        trace_id: str | None = None,
        parent_id: str | None = None,
    ) -> Span:
        """Start a new span. If no trace_id, starts a new trace."""
        tid = trace_id or uuid.uuid4().hex[:16]
        sid = uuid.uuid4().hex[:8]
        span = Span(trace_id=tid, span_id=sid, name=name, parent_id=parent_id)
        with self._lock:
            self._spans.setdefault(tid, []).append(span)
        return span

    def finish_span(self, span: Span, status: str = "ok", error: str | None = None) -> None:
        """Finish a span and optionally flush to Redis."""
        span.finish(status=status, error=error)
        if self._redis is not None:
            try:
                pipe = self._redis.pipeline()
                pipe.lpush(f"{TRACE_KEY}:{span.trace_id}", json.dumps(span.to_dict()))
                pipe.ltrim(f"{TRACE_KEY}:{span.trace_id}", 0, MAX_TRACES - 1)
                pipe.expire(f"{TRACE_KEY}:{span.trace_id}", 3600)
                pipe.execute()
            except Exception:
                pass

    def get_trace(self, trace_id: str) -> list[dict[str, Any]]:
        """Get all spans for a trace."""
        with self._lock:
            spans = self._spans.get(trace_id, [])
            return [s.to_dict() for s in spans]

    def get_all_traces(self) -> dict[str, list[dict[str, Any]]]:
        """Get all traces."""
        with self._lock:
            return {tid: [s.to_dict() for s in spans] for tid, spans in self._spans.items()}

    def clear(self) -> None:
        """Clear all traces."""
        with self._lock:
            self._spans.clear()


tracer = Tracer()
