"""Learning engine that stores experiences into Postgres."""
import os
import json
import psycopg2
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv('DATABASE_URL')

class LearningEngine:
    def __init__(self, database_url: str = None):
        self.database_url = database_url or DATABASE_URL

    def _conn(self):
        return psycopg2.connect(self.database_url)

    def store_experience(self, key: str, payload: dict):
        if not self.database_url:
            raise RuntimeError('DATABASE_URL not set')
        conn = self._conn()
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                CREATE TABLE IF NOT EXISTS experiences (
                    id SERIAL PRIMARY KEY,
                    key TEXT,
                    payload JSONB,
                    created_at TIMESTAMP DEFAULT now()
                )
                """)
                cur.execute("INSERT INTO experiences (key, payload) VALUES (%s, %s)", (key, json.dumps(payload)))
        conn.close()
