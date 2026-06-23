"""
Semantic Memory — vector/TF-IDF-based retrieval for meaning-level search.

``SemanticMemory`` implements the ``MemoryStore`` interface from
``memory.core`` using a pure-Python TF-IDF similarity engine.  It is
designed for *semantic* retrieval: finding items whose *meaning* is
close to a query, even when exact keywords don't match.

When the ``chromadb`` package is available, the store will transparently
use it as the vector backend.  Otherwise it falls back to the built-in
TF-IDF + cosine-similarity implementation (the same algorithm used in
``memory/vector_store.py``).

Use cases:
    - "Find past decisions about database architecture"
    - "What patterns did we use for authentication?"
    - "Show me similar projects to this new request"
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from memory.core import MemoryItem, MemoryStore, MemoryType


# ── Defaults ───────────────────────────────────────────────────────────────────

DEFAULT_DATA_DIR = Path("memory/data/semantic")
DEFAULT_DATA_FILE = DEFAULT_DATA_DIR / "store.json"


# ── TF-IDF Engine ──────────────────────────────────────────────────────────────

def _tokenize(text: str) -> List[str]:
    """Lowercase, split on word boundaries, filter empty tokens."""
    return [t for t in re.findall(r"\b\w+\b", text.lower()) if t]


def _tf(tokens: List[str]) -> Dict[str, float]:
    """Term frequency for a single document."""
    counts = Counter(tokens)
    total = len(tokens) or 1
    return {w: c / total for w, c in counts.items()}


def _idf(word: str, docs: List[List[str]]) -> float:
    """Inverse document frequency across a corpus."""
    n = len(docs) or 1
    df = sum(1 for d in docs if word in d)
    return math.log((n + 1) / (df + 1)) + 1


def _tfidf_vector(
    tokens: List[str],
    vocab: List[str],
    idf_cache: Dict[str, float],
) -> Dict[str, float]:
    tf = _tf(tokens)
    return {w: tf.get(w, 0) * idf_cache.get(w, 1) for w in vocab}


def _cosine(a: Dict[str, float], b: Dict[str, float]) -> float:
    keys = set(a) & set(b)
    dot = sum(a[k] * b[k] for k in keys)
    mag_a = math.sqrt(sum(v ** 2 for v in a.values()))
    mag_b = math.sqrt(sum(v ** 2 for v in b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


# ── Semantic Memory Store ──────────────────────────────────────────────────────

class SemanticMemory(MemoryStore):
    """Semantic memory store with TF-IDF retrieval (and optional ChromaDB backend).

    Args:
        data_dir: Directory for persistence.  Defaults to
            ``memory/data/semantic``.
        use_chroma: If ``True`` and ``chromadb`` is installed, use it as
            the vector backend.  Otherwise use the built-in TF-IDF engine.
    """

    def __init__(
        self,
        data_dir: Optional[str] = None,
        use_chroma: bool = False,
    ):
        self.data_dir = Path(data_dir) if data_dir else DEFAULT_DATA_DIR
        self.data_file = self.data_dir / "store.json"
        self._lock = threading.RLock()
        self._items: Dict[str, MemoryItem] = {}
        self._tokens: Dict[str, List[str]] = {}  # item_id → tokens
        self._use_chroma = use_chroma
        self._chroma_collection = None

        self._ensure_dirs()
        self._load()

        if use_chroma:
            self._init_chroma()

    # ── Internal helpers ──────────────────────────────────────────────────

    def _ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _load(self) -> None:
        if self.data_file.exists():
            try:
                data = json.loads(self.data_file.read_text(encoding="utf-8"))
                for item_dict in data.get("items", []):
                    item = MemoryItem.from_dict(item_dict)
                    self._items[item.id] = item
                    self._tokens[item.id] = _tokenize(
                        item.content + " " + " ".join(item.tags)
                    )
            except (json.JSONDecodeError, OSError):
                pass

    def _persist(self) -> None:
        self._ensure_dirs()
        data = {
            "items": [item.to_dict() for item in self._items.values()],
            "updated_at": time.time(),
        }
        tmp = self.data_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, self.data_file)

    def _init_chroma(self) -> None:
        try:
            import chromadb  # type: ignore
            client = chromadb.PersistentClient(path=str(self.data_dir / "chroma"))
            self._chroma_collection = client.get_or_create_collection(
                name="semantic_memory",
                metadata={"hnsw:space": "cosine"},
            )
        except ImportError:
            self._use_chroma = False

    def _item_text(self, item: MemoryItem) -> str:
        """Combine content + tags + metadata values into a single text blob."""
        parts = [item.content, " ".join(item.tags)]
        for v in item.metadata.values():
            if isinstance(v, str):
                parts.append(v)
        return " ".join(parts)

    def _tfidf_search(
        self,
        query: str,
        limit: int,
        memory_type: Optional[str],
    ) -> List[Tuple[float, MemoryItem]]:
        """Run TF-IDF cosine-similarity search over all items."""
        if not self._items:
            return []

        # Build corpus
        item_ids = list(self._items.keys())
        docs = [self._tokens.get(iid, []) for iid in item_ids]

        # Filter by memory_type if specified
        if memory_type:
            filtered_ids = [
                iid for iid in item_ids
                if self._items[iid].memory_type == memory_type
            ]
            if not filtered_ids:
                return []
            item_ids = filtered_ids
            docs = [self._tokens.get(iid, []) for iid in item_ids]

        vocab = list({w for tokens in docs for w in tokens})
        idf_cache = {w: _idf(w, docs) for w in vocab}

        query_tokens = _tokenize(query)
        query_vec = _tfidf_vector(query_tokens, vocab, idf_cache)

        scored: List[Tuple[float, MemoryItem]] = []
        for iid, tokens in zip(item_ids, docs):
            doc_vec = _tfidf_vector(tokens, vocab, idf_cache)
            score = _cosine(query_vec, doc_vec)
            if score > 0:
                item = self._items[iid]
                scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[:limit]

    def _chroma_search(
        self,
        query: str,
        limit: int,
        memory_type: Optional[str],
    ) -> List[Tuple[float, MemoryItem]]:
        """Run similarity search via ChromaDB."""
        if self._chroma_collection is None:
            return self._tfidf_search(query, limit, memory_type)

        where = {"memory_type": memory_type} if memory_type else None
        results = self._chroma_collection.query(
            query_texts=[query],
            n_results=limit,
            where=where,
        )

        scored: List[Tuple[float, MemoryItem]] = []
        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]
        for item_id, dist in zip(ids, distances):
            item = self._items.get(item_id)
            if item:
                # ChromaDB returns distances (lower = closer); convert to similarity
                score = 1.0 - dist if dist is not None else 0.0
                scored.append((max(0.0, score), item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored

    # ── MemoryStore interface ─────────────────────────────────────────────

    def save(self, item: MemoryItem) -> str:
        """Save a ``MemoryItem`` and index it for semantic search."""
        with self._lock:
            item.touch()
            self._items[item.id] = item
            self._tokens[item.id] = _tokenize(self._item_text(item))
            self._persist()

            if self._chroma_collection is not None:
                try:
                    self._chroma_collection.upsert(
                        ids=[item.id],
                        documents=[self._item_text(item)],
                        metadatas=[{"memory_type": item.memory_type}],
                    )
                except Exception:
                    pass

            return item.id

    def load(self, item_id: str) -> Optional[MemoryItem]:
        """Retrieve a ``MemoryItem`` by ID."""
        with self._lock:
            return self._items.get(item_id)

    def search(
        self,
        query: str,
        limit: int = 10,
        memory_type: Optional[str] = None,
    ) -> List[MemoryItem]:
        """Semantic search: find items whose meaning is closest to ``query``."""
        with self._lock:
            if self._use_chroma and self._chroma_collection is not None:
                scored = self._chroma_search(query, limit, memory_type)
            else:
                scored = self._tfidf_search(query, limit, memory_type)

            # Attach the similarity score to each returned item
            results: List[MemoryItem] = []
            for score, item in scored:
                item.relevance_score = round(score, 4)
                results.append(item)
            return results

    def delete(self, item_id: str) -> bool:
        """Delete an item by ID."""
        with self._lock:
            if item_id not in self._items:
                return False
            del self._items[item_id]
            self._tokens.pop(item_id, None)
            self._persist()
            if self._chroma_collection is not None:
                try:
                    self._chroma_collection.delete(ids=[item_id])
                except Exception:
                    pass
            return True

    def load_all(self) -> List[MemoryItem]:
        """Return all items."""
        with self._lock:
            return list(self._items.values())

    # ── Extended API ───────────────────────────────────────────────────────

    def save_raw(
        self,
        content: str,
        memory_type: str = MemoryType.PATTERN.value,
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

    def find_similar(
        self,
        content: str,
        limit: int = 5,
        exclude_id: Optional[str] = None,
    ) -> List[MemoryItem]:
        """Find items similar to the given content string.

        Args:
            content: The text to compare against.
            limit: Maximum number of results.
            exclude_id: Optional item ID to exclude from results.
        """
        results = self.search(content, limit=limit + 1)
        if exclude_id:
            results = [r for r in results if r.id != exclude_id]
        return results[:limit]

    def get_stats(self) -> Dict[str, Any]:
        """Return summary statistics about the store."""
        with self._lock:
            type_counts: Dict[str, int] = {}
            for item in self._items.values():
                mt = item.memory_type
                type_counts[mt] = type_counts.get(mt, 0) + 1
            return {
                "total_items": len(self._items),
                "by_type": type_counts,
                "backend": "chromadb" if self._use_chroma and self._chroma_collection else "tfidf",
                "data_dir": str(self.data_dir),
            }


__all__ = ["SemanticMemory"]
