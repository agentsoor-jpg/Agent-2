"""Planner adapter: HTTP client with retry fallback to Redis publish."""
import os
import json
import requests
from loguru import logger
from agents.agent_base import AgentAdapter
from utils.retry import retry

class PlannerAdapter(AgentAdapter):
    def __init__(self, base_url: str = None):
        super().__init__("planner", base_url)

    @retry(retries=3, backoff=1.0)
    def call(self, payload: dict) -> dict:
        # Prefer HTTP if URL provided
        if self.base_url:
            headers = {"Content-Type": "application/json"}
            token = os.getenv("AGENT_TOKEN")
            if token:
                headers["Authorization"] = f"Bearer {token}"
            resp = requests.post(self.base_url.rstrip('/') + "/task", json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            return resp.json()

        # Fallback: publish to redis channel
        import redis
        r = redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"))
        topic = f"agent:planner:in"
        r.publish(topic, json.dumps(payload))
        return {"status": "published", "topic": topic}
