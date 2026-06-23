"""Event Bus - Pub/sub messaging between system components."""
import uuid
import time
import asyncio
from typing import Any, Callable, Dict, List


class EventBus:
    """In-memory event bus with subscriber dispatch."""

    def __init__(self) -> None:
        self.subscribers: Dict[str, List[Callable]] = {}
        self.history: List[dict] = []

    async def publish(self, etype: str, data: Any, source: str = "system") -> dict:
        """Publish an event and notify all subscribers for this event type."""
        ev = {
            "event_id": str(uuid.uuid4()),
            "event_type": etype,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source": source,
            "data": data,
        }
        self.history.append(ev)

        # Dispatch to all subscribers registered for this event type
        handlers = self.subscribers.get(etype, [])
        for cb in handlers:
            try:
                result = cb(ev)
                # Support both sync and async callbacks
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass  # Don't let one handler failure block others

        # Also dispatch to wildcard subscribers
        for cb in self.subscribers.get("*", []):
            try:
                result = cb(ev)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass

        return ev

    def subscribe(self, etype: str, cb: Callable) -> None:
        """Register a callback for an event type."""
        if etype not in self.subscribers:
            self.subscribers[etype] = []
        self.subscribers[etype].append(cb)

    def unsubscribe(self, etype: str, cb: Callable) -> None:
        """Remove a callback for an event type."""
        if etype in self.subscribers:
            self.subscribers[etype] = [h for h in self.subscribers[etype] if h is not cb]
