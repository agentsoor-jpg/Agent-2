"""Chroma DB adapter wrapper (minimal)."""
import os
try:
    import chromadb
    from chromadb.config import Settings
except Exception:
    chromadb = None

class ChromaAdapter:
    def __init__(self, persist_directory: str = None):
        self.persist_directory = persist_directory or os.getenv('CHROMA_DIR', './chroma_db')
        self.client = None
        if chromadb:
            self.client = chromadb.Client(Settings(chroma_db_impl="duckdb+parquet", persist_directory=self.persist_directory))

    def is_available(self) -> bool:
        return self.client is not None

    def create_collection(self, name: str):
        if not self.client:
            raise RuntimeError('Chroma not available')
        return self.client.create_collection(name=name)
