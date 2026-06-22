"""Meta Agent: coordinate between agents using Redis Pub/Sub or HTTP adapters."""
import os
import json
from loguru import logger
from infra.redis_pubsub import RedisPubSub

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

class MetaAgent:
    def __init__(self, pubsub: RedisPubSub = None):
        self.pubsub = pubsub or RedisPubSub(REDIS_URL)

    def execute(self, agent_name: str, payload: dict):
        """Dispatch a task to a concrete agent. Prefer Pub/Sub, fallback to HTTP via Router."""
        try:
            topic = f"agent:{agent_name}:in"
            message = json.dumps(payload)
            # Publish and return an ack
            self.pubsub.publish(topic, message)
            logger.info(f"Published to {topic}")
            return {"status": "published", "topic": topic}
        except Exception as e:
            logger.warning(f"Redis publish failed: {e}")
            # Fallback: minimal HTTP attempt if environment provides URL
            from orchestrator.router import Router
            router = Router()
            url = router.get_agent_url(agent_name)
            if url:
                import requests
                headers = {"Content-Type": "application/json"}
                token = os.getenv("AGENT_TOKEN")
                if token:
                    headers["Authorization"] = f"Bearer {token}"
                resp = requests.post(url, json=payload, headers=headers, timeout=10)
                resp.raise_for_status()
                return resp.json()
            raise
