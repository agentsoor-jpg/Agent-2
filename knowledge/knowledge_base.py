"""Knowledge base — stores and retrieves project knowledge with semantic search.

Uses the vectorstore adapter for semantic retrieval and maintains a
structured knowledge graph of facts, decisions, and patterns.
"""

import os
import json
import time
import logging
from pathlib import Path
from typing import Any

from vectorstore.chroma_adapter import ChromaAdapter

logger = logging.getLogger(__name__)

KB_PATH = os.getenv("KB_PATH", "state/knowledge.json")


class KnowledgeBase:
    """Project knowledge base with semantic search and structured storage."""

    def __init__(self, vectorstore: ChromaAdapter | None = None) -> None:
        self._vectorstore = vectorstore or ChromaAdapter(collection_name="aios_knowledge")
        self._path = Path(KB_PATH)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._entries: dict[str, dict[str, Any]] = {}
        self._load()

    def add(
        self,
        content: str,
        category: str = "general",
        metadata: dict[str, Any] | None = None,
        entry_id: str | None = None,
    ) -> dict[str, Any]:
        """Add a knowledge entry."""
        import hashlib
        eid = entry_id or hashlib.sha256(content.encode()).hexdigest()[:16]

        entry = {
            "id": eid,
            "content": content,
            "category": category,
            "metadata": metadata or {},
            "created_at": time.time(),
            "access_count": 0,
        }

        self._entries[eid] = entry

        # Also add to vector store for semantic search
        self._vectorstore.add(
            documents=[content],
            metadatas=[{"category": category, "id": eid, **(metadata or {})}],
            ids=[eid],
        )

        self._save()
        logger.info("Knowledge entry added: %s (category=%s)", eid, category)
        return entry

    def get(self, entry_id: str) -> dict[str, Any] | None:
        """Get a specific knowledge entry by ID."""
        entry = self._entries.get(entry_id)
        if entry:
            entry["access_count"] = entry.get("access_count", 0) + 1
            self._save()
        return entry

    def search(
        self,
        query: str,
        n_results: int = 5,
        category: str | None = None,
    ) -> dict[str, Any]:
        """Search the knowledge base semantically."""
        where = {"category": category} if category else None
        results = self._vectorstore.query(
            query_text=query,
            n_results=n_results,
            where=where,
        )

        if not results.get("success"):
            return results

        # Enrich with full entries
        enriched = []
        for i, doc in enumerate(results.get("documents", [])):
            entry_id = results.get("ids", [None] * len(results.get("documents", [])))[i] if i < len(results.get("ids", [])) else None
            entry = self._entries.get(entry_id, {})
            enriched.append({
                "id": entry_id,
                "content": doc,
                "category": entry.get("category", ""),
                "metadata": entry.get("metadata", {}),
                "score": 1 - results.get("distances", [0])[i] if i < len(results.get("distances", [])) else 0,
            })

        return {"success": True, "results": enriched, "count": len(enriched)}

    def list_entries(self, category: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """List knowledge entries, optionally filtered by category."""
        entries = list(self._entries.values())
        if category:
            entries = [e for e in entries if e["category"] == category]
        entries.sort(key=lambda e: e.get("created_at", 0), reverse=True)
        return entries[:limit]

    def update(self, entry_id: str, content: str | None = None, metadata: dict | None = None) -> dict[str, Any]:
        """Update a knowledge entry."""
        entry = self._entries.get(entry_id)
        if entry is None:
            return {"success": False, "error": "Entry not found"}

        if content is not None:
            entry["content"] = content
            # Re-index in vector store
            self._vectorstore.delete([entry_id])
            self._vectorstore.add(
                documents=[content],
                metadatas=[{"category": entry["category"], "id": entry_id, **entry.get("metadata", {})}],
                ids=[entry_id],
            )

        if metadata is not None:
            entry["metadata"].update(metadata)

        entry["updated_at"] = time.time()
        self._save()
        return {"success": True, "entry": entry}

    def delete(self, entry_id: str) -> dict[str, Any]:
        """Delete a knowledge entry."""
        if entry_id not in self._entries:
            return {"success": False, "error": "Entry not found"}

        del self._entries[entry_id]
        self._vectorstore.delete([entry_id])
        self._save()
        return {"success": True, "deleted": entry_id}

    def get_categories(self) -> list[str]:
        """Get all unique categories."""
        return list(set(e["category"] for e in self._entries.values()))

    def count(self) -> int:
        """Get total entry count."""
        return len(self._entries)

    def _load(self) -> None:
        if self._path.exists():
            try:
                self._entries = json.loads(self._path.read_text())
            except (json.JSONDecodeError, IOError) as exc:
                logger.warning("Failed to load knowledge base: %s", exc)

    def _save(self) -> None:
        try:
            self._path.write_text(json.dumps(self._entries, indent=2, default=str))
        except IOError as exc:
            logger.error("Failed to save knowledge base: %s", exc)


knowledge_base = KnowledgeBase()
