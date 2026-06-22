"""Orchestrator main: service discovery, agent calls with retry, integration with Redis Pub/Sub."""
import os
import time
import json
import requests
from loguru import logger
from infra.redis_pubsub import RedisPubSub
from orchestrator.router import Router
from orchestrator.workflow_engine import WorkflowEngine

# Configure logger
logger.add(lambda msg: print(msg, end=""))

# Service discovery via env vars
OPENHANDS_URL = os.getenv("OPENHANDS_URL", "http://localhost:3001")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
AGENT_TOKEN = os.getenv("AGENT_TOKEN")

router = Router()
pubsub = RedisPubSub(REDIS_URL)
engine = WorkflowEngine(router=router, pubsub=pubsub)


def call_agent_http(agent_url: str, payload: dict, retries: int = 3, backoff: float = 1.0):
    headers = {"Content-Type": "application/json"}
    if AGENT_TOKEN:
        headers["Authorization"] = f"Bearer {AGENT_TOKEN}"

    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(agent_url, json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"Attempt {attempt} failed calling {agent_url}: {e}")
            if attempt == retries:
                logger.error(f"All {retries} attempts failed for {agent_url}")
                raise
            time.sleep(backoff * attempt)


def main():
    logger.info("Orchestrator starting...")
    logger.info(f"OpenHands URL: {OPENHANDS_URL}")
    # Example usage of workflow engine
    try:
        sample_workflow = {
            "id": "wf-1",
            "tasks": [
                {"id": "t1", "agent": "planner", "input": {"goal": "plan something"}},
                {"id": "t2", "agent": "verifier", "input": {"check": "completeness"}},
            ],
        }
        result = engine.run_workflow(sample_workflow)
        logger.info(f"Workflow result: {result}")
    except Exception as e:
        logger.exception("Workflow execution failed")


if __name__ == '__main__':
    main()
