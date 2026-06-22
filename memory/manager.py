"""Simple shared memory manager using Redis as backend."""
import os
import json
import redis

class MemoryManager:
    _instance = None

    def __new__(cls, url: str = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init(url or os.getenv('REDIS_URL', 'redis://localhost:6379'))
        return cls._instance

    def _init(self, url):
        self.client = redis.from_url(url)

    def set(self, key: str, value):
        self.client.set(key, json.dumps(value))

    def get(self, key: str):
        v = self.client.get(key)
        if v is None:
            return None
        return json.loads(v)

    def delete(self, key: str):
        self.client.delete(key)
