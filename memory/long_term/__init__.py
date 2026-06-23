"""
Long-Term Memory — file-based persistent memory store.

``PersistentMemory`` implements the ``MemoryStore`` interface from
``memory.core`` using JSON files on disk.  It is designed for durability
across orchestrator restarts and for storing items that should survive
indefinitely (decisions, patterns, learned preferences, project records).

Storage layout::

    <base_dir>/
        index.json          # id → {file, memory_type, tags, ...}
        items/
            <id>.json       # one MemoryItem per file

The index file is kept in memory after load and flushed on every mutation,
so reads are fast and writes are atomic (write-to-temp then rename).
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from memory.core import MemoryItem, MemoryStore, MemoryType


# ── Default storage location ───────────────────────────────────────────────────

DEFAULT_BASE_DIR = Path("memory/data/long_term")


# ── Persistent Memory Store ────────────────────────────────────────────────────

class PersistentMemory(MemoryStore):
    """File-based long-term memory store.

    Args:
        base_dir: Root directory for storage.  Defaults to
            ``memory/data/long_term``.
    """

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir) if base_dir else DEFAULT_BASE_DIR
        self.items_dir = self.base_dir / "items"
        self.index_file = self.base_dir / "index.json"
        self._lock = threading.RLock()
        self._index: Dict[str, Dict[str, Any]] = {}
        self._ensure_dirs()
        self._load_index()

    # ── Internal helpers ──────────────────────────────────────────────────

    def _ensure_dirs(self) -> None:
        self.items_dir.mkdir(parents=True, exist_ok=True)

    def _load_index(self) -> None:
        if self.index_file.exists():
            try:
                self._index = json.loads(self.index_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._index = {}
        else:
            self._index = {}

    def _save_index(self) -> None:
        self._ensure_dirs()
        self._atomic_write(self.index_file, json.dumps(self._index, indent=2))

    def _atomic_write(self, path: Path, content: str) -> None:
        """Write to a temp file then atomically rename (crash-safe)."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(path.parent), prefix=".tmp_", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp_path, path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _item_path(self, item_id: str) -> Path:
        return self.items_dir / f"{item_id}.json"

    # ── MemoryStore interface ─────────────────────────────────────────────

    def save(self, item: MemoryItem) -> str:
        """Persist a ``MemoryItem`` to disk and update the index."""
        with self._lock:
            item.touch()
            path = self._item_path(item.id)
            self._atomic_write(path, json.dumps(item.to_dict(), indent=2, default=str))

            self._index[item.id] = {
                "file": path.name,
                "memory_type": item.memory_type,
                "tags": item.tags,
                "source": item.source,
                "workflow_id": item.workflow_id,
                "agent_id": item.agent_id,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            self._save_index()
            return item.id

    def load(self, item_id: str) -> Optional[MemoryItem]:
        """Retrieve a ``MemoryItem`` by ID."""
        with self._lock:
            if item_id not in self._index:
                return None
            path = self._item_path(item_id)
            if not path.exists():
                # Index is stale — clean up
                del self._index[item_id]
                self._save_index()
                return None
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return MemoryItem.from_dict(data)
            except (json.JSONDecodeError, OSError):
                return None

    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[str] = None,
    ) -> List[MemoryItem]:
        """Keyword-based search over all items.

        Matching is case-insensitive substring search on ``content`` and
        ``tags``.  Results are ranked by ``relevance_score`` and recency.
        """
        results: List[MemoryItem] = []
        for item_id in list(self._index.keys()):
            entry = self._index[item_id]
            if memory_type and entry.get("memory_type") != memory_type:
                continue
            item = self.load(item_id)
            if item is None:
                continue
            if item.matches(query):
                results.append(item)

        # Sort by relevance_score (desc), then by updated_at (desc)
        results.sort(key=lambda x: (x.relevance_score, x.updated_at), reverse=True)
        return results[:limit]

    def delete(self, item_id: str) -> bool:
        """Delete an item by ID."""
        with self._lock:
            if item_id not in self._index:
                return False
            path = self._item_path(item_id)
            if path.exists():
                path.unlink()
            del self._index[item_id]
            self._save_index()
            return True

    def load_all(self) -> List[MemoryItem]:
        """Load all items from disk."""
        items: List[MemoryItem] = []
        for item_id in list(self._index.keys()):
            item = self.load(item_id)
            if item is not None:
                items.append(item)
        return items

    # ── Extended API ───────────────────────────────────────────────────────

    def save_raw(
        self,
        content: str,
        memory_type: str = MemoryType.CONTEXT.value,
        tags: Optional[List[str]] = None,
        source: str = "",
        workflow_id: str = "",
        agent_id: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Convenience method: create and save a ``MemoryItem`` in one call."""
        item = MemoryItem(
            content=content,
            memory_type=memory_type,
            tags=tags or [],
            source=source,
            workflow_id=workflow_id,
            agent_id=agent_id,
            metadata=metadata or {},
        )
        return self.save(item)

    def get_by_type(self, memory_type: str) -> List[MemoryItem]:
        """Return all items of a given ``MemoryType`` (uses index for speed)."""
        item_ids = [
            iid for iid, entry in self._index.items()
            if entry.get("memory_type") == memory_type
        ]
        items: List[MemoryItem] = []
        for iid in item_ids:
            item = self.load(iid)
            if item is not None:
                items.append(item)
        return items

    def get_by_workflow(self, workflow_id: str) -> List[MemoryItem]:
        """Return all items for a given workflow (uses index for speed)."""
        item_ids = [
            iid for iid, entry in self._index.items()
            if entry.get("workflow_id") == workflow_id
        ]
        items: List[MemoryItem] = []
        for iid in item_ids:
            item = self.load(iid)
            if item is not None:
                items.append(item)
        return items

    def get_stats(self) -> Dict[str, Any]:
        """Return summary statistics about the store."""
        type_counts: Dict[str, int] = {}
        for entry in self._index.values():
            mt = entry.get("memory_type", "unknown")
            type_counts[mt] = type_counts.get(mt, 0) + 1
        return {
            "total_items": len(self._index),
            "by_type": type_counts,
            "base_dir": str(self.base_dir),
        }

    def compact(self) -> int:
        """Remove index entries whose files no longer exist on disk.

        Returns the number of stale entries removed.
        """
        removed = 0
        with self._lock:
            for item_id in list(self._index.keys()):
                if not self._item_path(item_id).exists():
                    del self._index[item_id]
                    removed += 1
            if removed:
                self._save_index()
        return removed


__all__ = ["PersistentMemory"]
