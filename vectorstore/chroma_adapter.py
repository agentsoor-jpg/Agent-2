"""ChromaDB adapter — vector storage with TF-IDF fallback.

Uses ChromaDB when available for real vector embeddings. Falls back to
a JSON-backed TF-IDF similarity store when ChromaDB is not installed.
"""

import os
import json
import math
import logging
import hashlib
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CHROMA_PATH = os.getenv("CHROMA_PATH", "state/chroma")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "aios_knowledge")

try:
    import chromadb
    HAS_CHROMA = True
except ImportError:
    HAS_CHROMA = False
    logger.warning("chromadb not installed; using TF-IDF fallback")


class ChromaAdapter:
    """Vector store adapter with ChromaDB backend and TF-IDF fallback."""

    def __init__(self, collection_name: str | None = None) -> None:
        self._collection_name = collection_name or COLLECTION_NAME
        self._client = None
        self._collection = None
        self._fallback_store: list[dict[str, Any]] = []
        self._fallback_path = Path(CHROMA_PATH) / "fallback_store.json"

        if HAS_CHROMA:
            try:
                Path(CHROMA_PATH).mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(path=CHROMA_PATH)
                self._collection = self._client.get_or_create_collection(
                    name=self._collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
                logger.info("ChromaDB connected: %s", CHROMA_PATH)
            except Exception as exc:
                logger.warning("ChromaDB init failed (%s), using TF-IDF fallback", exc)
                self._client = None
                self._collection = None

        self._load_fallback()

    def add(
        self,
        documents: list[str],
        metadatas: list[dict] | None = None,
        ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Add documents to the vector store."""
        if not documents:
            return {"success": False, "error": "No documents provided"}

        doc_ids = ids or [self._hash(doc) for doc in documents]
        metas = metadatas or [{} for _ in documents]

        if self._collection is not None:
            try:
                self._collection.add(
                    documents=documents,
                    metadatas=metas,
                    ids=doc_ids,
                )
                return {"success": True, "count": len(documents), "ids": doc_ids}
            except Exception as exc:
                logger.error("ChromaDB add failed: %s", exc)

        # Fallback: store in JSON
        for doc, meta, doc_id in zip(documents, metas, doc_ids):
            self._fallback_store.append({
                "id": doc_id,
                "document": doc,
                "metadata": meta,
            })
        self._save_fallback()
        return {"success": True, "count": len(documents), "ids": doc_ids, "backend": "fallback"}

    def query(
        self,
        query_text: str,
        n_results: int = 5,
        where: dict | None = None,
    ) -> dict[str, Any]:
        """Query the vector store for similar documents."""
        if self._collection is not None:
            try:
                kwargs: dict[str, Any] = {
                    "query_texts": [query_text],
                    "n_results": n_results,
                }
                if where:
                    kwargs["where"] = where
                results = self._collection.query(**kwargs)
                return {
                    "success": True,
                    "documents": results.get("documents", [[]])[0],
                    "metadatas": results.get("metadatas", [[]])[0],
                    "distances": results.get("distances", [[]])[0],
                    "ids": results.get("ids", [[]])[0],
                    "backend": "chromadb",
                }
            except Exception as exc:
                logger.error("ChromaDB query failed: %s", exc)

        # Fallback: TF-IDF similarity
        return self._tfidf_query(query_text, n_results)

    def delete(self, ids: list[str]) -> dict[str, Any]:
        """Delete documents by ID."""
        if self._collection is not None:
            try:
                self._collection.delete(ids=ids)
                return {"success": True, "deleted": len(ids)}
            except Exception as exc:
                logger.error("ChromaDB delete failed: %s", exc)

        self._fallback_store = [d for d in self._fallback_store if d["id"] not in ids]
        self._save_fallback()
        return {"success": True, "deleted": len(ids), "backend": "fallback"}

    def count(self) -> int:
        """Get total document count."""
        if self._collection is not None:
            try:
                return self._collection.count()
            except Exception:
                pass
        return len(self._fallback_store)

    def _tfidf_query(self, query_text: str, n_results: int) -> dict[str, Any]:
        """Simple TF-IDF similarity search fallback."""
        if not self._fallback_store:
            return {"success": True, "documents": [], "metadatas": [], "distances": [], "ids": [], "backend": "fallback"}

        query_terms = set(query_text.lower().split())
        scored: list[tuple[float, dict[str, Any]]] = []

        for entry in self._fallback_store:
            doc_terms = set(entry["document"].lower().split())
            if not doc_terms:
                scored.append((0, entry))
                continue
            # Jaccard similarity as a simple metric
            intersection = len(query_terms & doc_terms)
            union = len(query_terms | doc_terms)
            score = intersection / union if union > 0 else 0
            scored.append((score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:n_results]

        return {
            "success": True,
            "documents": [e["document"] for _, e in top],
            "metadatas": [e["metadata"] for _, e in top],
            "distances": [1 - s for s, _ in top],
            "ids": [e["id"] for _, e in top],
            "backend": "fallback",
        }

    def _load_fallback(self) -> None:
        if self._fallback_path.exists():
            try:
                self._fallback_store = json.loads(self._fallback_path.read_text())
            except (json.JSONDecodeError, IOError):
                self._fallback_store = []

    def _save_fallback(self) -> None:
        self._fallback_path.parent.mkdir(parents=True, exist_ok=True)
        self._fallback_path.write_text(json.dumps(self._fallback_store, indent=2))

    @staticmethod
    def _hash(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:16]


chroma_adapter = ChromaAdapter()
