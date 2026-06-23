"""
Short-Term / Working Memory — TTL-based in-process memory store.

``WorkingMemory`` implements the ``MemoryStore`` interface from
``memory.core`` using an in-process dictionary with optional per-item
TTL (time-to-live).  It is designed for the *working context* of an
active workflow: items that are useful right now but can be discarded
once the workflow completes or after a configurable expiry.

Key features:
    - O(1) save / load / delete by ID
    - Automatic expiry of items past their ``expires_at`` timestamp
    - LRU-style eviction when ``max_size`` is reached
    - Thread-safe (uses a re-entrant lock)
    - No external dependencies (pure stdlib)
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from memory.core import MemoryItem, MemoryStore, MemoryType


# ── Working Memory Store ───────────────────────────────────────────────────────

class WorkingMemory(MemoryStore):
    """In-process, TTL-based working memory.

    Args:
        max_size: Maximum number of items to retain.  When this limit is
            reached, the least-recently-accessed item is evicted.
        default_ttl: Default time-to-live in seconds for items that do not
            specify an explicit ``expires_at``.  ``None`` means no expiry.
    """

    def __init__(
        self,
        max_size: int = 1000,
        default_ttl: Optional[float] = None,
    ):
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._lock = threading.RLock()
        # OrderedDict preserves insertion/access order for LRU eviction
        self._items: "OrderedDict[str, MemoryItem]" = OrderedDict()

    # ── Internal helpers ──────────────────────────────────────────────────

    def _is_expired(self, item: MemoryItem, now: Optional[float] = None) -> bool:
        return item.is_expired(now)

    def _evict_if_needed(self) -> None:
        """Evict expired items and enforce ``max_size`` via LRU."""
        now = time.time()

        # First pass: remove expired items
        expired_ids = [
            iid for iid, item in self._items.items()
            if self._is_expired(item, now)
        ]
        for iid in expired_ids:
            del self._items[iid]

        # Second pass: enforce max_size (evict least-recently-accessed)
        while len(self._items) > self.max_size:
            self._items.popitem(last=False)

    # ── MemoryStore interface ─────────────────────────────────────────────

    def save(self, item: MemoryItem) -> str:
        """Save or update a ``MemoryItem`` in working memory."""
        with self._lock:
            # Apply default TTL if item has no expiry
            if item.expires_at is None and self.default_ttl is not None:
                item.expires_at = time.time() + self.default_ttl

            item.touch()
            # If the item already exists, move it to the end (most-recently-used)
            if item.id in self._items:
                del self._items[item.id]
            self._items[item.id] = item
            self._items.move_to_end(item.id)
            self._evict_if_needed()
            return item.id

    def load(self, item_id: str) -> Optional[MemoryItem]:
        """Retrieve a ``MemoryItem`` by ID.  Returns ``None`` if not found or expired."""
        with self._lock:
            item = self._items.get(item_id)
            if item is None:
                return None
            if self._is_expired(item):
                del self._items[item_id]
                return None
            # Mark as recently accessed
            self._items.move_to_end(item_id)
            return item

    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[str] = None,
    ) -> List[MemoryItem]:
        """Keyword-based search over non-expired items."""
        with self._lock:
            now = time.time()
            results: List[MemoryItem] = []
            for item in self._items.values():
                if self._is_expired(item, now):
                    continue
                if memory_type and item.memory_type != memory_type:
                    continue
                if item.matches(query):
                    results.append(item)

            results.sort(
                key=lambda x: (x.relevance_score, x.updated_at),
                reverse=True,
            )
            return results[:limit]

    def delete(self, item_id: str) -> bool:
        """Delete an item by ID."""
        with self._lock:
            if item_id in self._items:
                del self._items[item_id]
                return True
            return False

    def load_all(self) -> List[MemoryItem]:
        """Return all non-expired items."""
        with self._lock:
            now = time.time()
            return [
                item for item in self._items.values()
                if not self._is_expired(item, now)
            ]

    def count(self) -> int:
        """Return the number of non-expired items."""
        with self._lock:
            now = time.time()
            return sum(
                1 for item in self._items.values()
                if not self._is_expired(item, now)
            )

    def clear(self) -> int:
        """Remove all items.  Returns the number removed."""
        with self._lock:
            count = len(self._items)
            self._items.clear()
            return count

    def prune_expired(self) -> int:
        """Remove all expired items.  Returns the number removed."""
        with self._lock:
            now = time.time()
            expired_ids = [
                iid for iid, item in self._items.items()
                if self._is_expired(item, now)
            ]
            for iid in expired_ids:
                del self._items[iid]
            return len(expired_ids)

    # ── Extended API ───────────────────────────────────────────────────────

    def save_raw(
        self,
        content: str,
        memory_type: str = MemoryType.CONTEXT.value,
        tags: Optional[List[str]] = None,
        source: str = "",
        workflow_id: str = "",
        agent_id: str = "",
        ttl: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Convenience method: create and save a ``MemoryItem`` in one call.

        Args:
            ttl: Time-to-live in seconds.  If provided, overrides
                ``default_ttl`` for this item.
        """
        expires_at = None
        if ttl is not None:
            expires_at = time.time() + ttl

        item = MemoryItem(
            content=content,
            memory_type=memory_type,
            tags=tags or [],
            source=source,
            workflow_id=workflow_id,
            agent_id=agent_id,
            metadata=metadata or {},
            expires_at=expires_at,
        )
        return self.save(item)

    def get_context_window(self, max_items: int = 20) -> List[MemoryItem]:
        """Return the most-recently-accessed items, up to ``max_items``.

        Useful for building a context window for an agent: the items
        returned are the ones most recently touched, which are likely
        to be the most relevant for the current step.
        """
        with self._lock:
            now = time.time()
            items = [
                item for item in self._items.values()
                if not self._is_expired(item, now)
            ]
            # Sort by updated_at descending (most recent first)
            items.sort(key=lambda x: x.updated_at, reverse=True)
            return items[:max_items]

    def get_stats(self) -> Dict[str, Any]:
        """Return summary statistics about the working memory."""
        with self._lock:
            now = time.time()
            total = len(self._items)
            expired = sum(
                1 for item in self._items.values()
                if self._is_expired(item, now)
            )
            type_counts: Dict[str, int] = {}
            for item in self._items.values():
                if not self._is_expired(item, now):
                    mt = item.memory_type
                    type_counts[mt] = type_counts.get(mt, 0) + 1
            return {
                "total_items": total,
                "active_items": total - expired,
                "expired_items": expired,
                "max_size": self.max_size,
                "by_type": type_counts,
            }


__all__ = ["WorkingMemory"]
