"""
Memory Core — the base interface for all memory subsystems.

This module defines ``MemoryItem`` (the canonical unit of memory) and
``MemoryStore`` (an abstract base class that every concrete memory backend
implements).  The concrete implementations live in sibling packages:

    - ``memory.short_term``   — TTL-based working memory (in-process)
    - ``memory.long_term``    — file-based persistent memory
    - ``memory.semantic``     — vector / TF-IDF semantic retrieval
    - ``memory.project_history`` — execution-outcome tracking

All memory backends share the same ``save / load / search / delete`` interface,
so the orchestrator can treat them polymorphically.
"""

from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# ── Memory Types ───────────────────────────────────────────────────────────────

class MemoryType(str, Enum):
    """Classification of memory items by source and purpose."""
    DECISION = "decision"
    FILE_STATE = "file_state"
    ERROR = "error"
    PATTERN = "pattern"
    PREFERENCE = "preference"
    WORKFLOW_RESULT = "workflow_result"
    CONTEXT = "context"
    LEARNING = "learning"


# ── Memory Item ────────────────────────────────────────────────────────────────

@dataclass
class MemoryItem:
    """A single unit of memory.

    Every memory record in the system — whether in short-term, long-term,
    semantic, or project-history storage — is represented as a
    ``MemoryItem``.  This uniform shape makes it easy to move items between
    stores (e.g. promoting a short-term item to long-term).
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    content: str = ""
    memory_type: str = MemoryType.CONTEXT.value
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    source: str = ""  # e.g. "agent:openhands", "workflow:wf-123"
    workflow_id: str = ""
    agent_id: str = ""
    relevance_score: float = 1.0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None  # Unix timestamp; None = never expires

    # ── Serialisation ─────────────────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type,
            "metadata": self.metadata,
            "tags": self.tags,
            "source": self.source,
            "workflow_id": self.workflow_id,
            "agent_id": self.agent_id,
            "relevance_score": self.relevance_score,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryItem":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data.get("content", ""),
            memory_type=data.get("memory_type", MemoryType.CONTEXT.value),
            metadata=data.get("metadata", {}),
            tags=data.get("tags", []),
            source=data.get("source", ""),
            workflow_id=data.get("workflow_id", ""),
            agent_id=data.get("agent_id", ""),
            relevance_score=data.get("relevance_score", 1.0),
            created_at=data.get("created_at", time.time()),
            updated_at=data.get("updated_at", time.time()),
            expires_at=data.get("expires_at"),
        )

    # ── Helpers ────────────────────────────────────────────────────────────

    def is_expired(self, now: Optional[float] = None) -> bool:
        """Check if this item has passed its ``expires_at`` timestamp."""
        if self.expires_at is None:
            return False
        return (now or time.time()) > self.expires_at

    def touch(self) -> None:
        """Update the ``updated_at`` timestamp to now."""
        self.updated_at = time.time()

    def matches(self, query: str) -> bool:
        """Simple case-insensitive substring match on content + tags."""
        q = query.lower()
        if q in self.content.lower():
            return True
        return any(q in tag.lower() for tag in self.tags)


# ── Memory Store (Abstract Base) ───────────────────────────────────────────────

class MemoryStore(ABC):
    """Abstract base class for all memory backends.

    Every concrete memory store must implement ``save``, ``load``,
    ``search``, and ``delete``.  This interface is intentionally minimal so
    that backends with very different storage mechanisms (in-process dicts,
    JSON files, vector databases) can all satisfy it.
    """

    @abstractmethod
    def save(self, item: MemoryItem) -> str:
        """Persist a ``MemoryItem`` and return its ID."""
        ...

    @abstractmethod
    def load(self, item_id: str) -> Optional[MemoryItem]:
        """Retrieve a ``MemoryItem`` by ID, or ``None`` if not found."""
        ...

    @abstractmethod
    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[str] = None,
    ) -> List[MemoryItem]:
        """Search for items matching ``query``.

        Args:
            query: Search string (keyword or natural language).
            limit: Maximum number of results.
            memory_type: Optional filter by ``MemoryType`` value.

        Returns:
            List of matching ``MemoryItem`` objects, best matches first.
        """
        ...

    @abstractmethod
    def delete(self, item_id: str) -> bool:
        """Delete an item by ID.  Returns ``True`` if an item was deleted."""
        ...

    # ── Optional methods with default implementations ─────────────────────

    def save_many(self, items: List[MemoryItem]) -> List[str]:
        """Save multiple items.  Returns list of IDs."""
        return [self.save(item) for item in items]

    def load_all(self) -> List[MemoryItem]:
        """Load all items (override for efficiency).  Default: not supported."""
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support load_all()"
        )

    def count(self) -> int:
        """Return the number of items in the store."""
        return len(self.load_all())

    def clear(self) -> int:
        """Remove all items.  Returns the number of items removed."""
        items = self.load_all()
        for item in items:
            self.delete(item.id)
        return len(items)

    def update(self, item_id: str, updates: Dict[str, Any]) -> Optional[MemoryItem]:
        """Partially update an item.  Returns the updated item or ``None``."""
        item = self.load(item_id)
        if item is None:
            return None
        for key, value in updates.items():
            if hasattr(item, key):
                setattr(item, key, value)
        item.touch()
        self.save(item)
        return item

    def get_by_workflow(self, workflow_id: str) -> List[MemoryItem]:
        """Return all items associated with a given workflow ID."""
        return [
            item for item in self.load_all()
            if item.workflow_id == workflow_id
        ]

    def get_by_agent(self, agent_id: str) -> List[MemoryItem]:
        """Return all items produced by a given agent."""
        return [
            item for item in self.load_all()
            if item.agent_id == agent_id
        ]

    def get_by_type(self, memory_type: str) -> List[MemoryItem]:
        """Return all items of a given ``MemoryType``."""
        return [
            item for item in self.load_all()
            if item.memory_type == memory_type
        ]

    def prune_expired(self) -> int:
        """Remove all expired items.  Returns the number removed."""
        removed = 0
        for item in self.load_all():
            if item.is_expired():
                self.delete(item.id)
                removed += 1
        return removed


__all__ = [
    "MemoryType",
    "MemoryItem",
    "MemoryStore",
]
