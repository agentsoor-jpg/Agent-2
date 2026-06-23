"""Orchestrator web app — Flask server with workflow dispatch and SSE streaming.

Endpoints:
  GET  /                  — Serve frontend
  GET  /health            — Health check
  POST /workflows/<type>  — Dispatch a new workflow
  GET  /workflows/<id>/status — Get workflow status
  GET  /agents/status     — Get all agent health status
  GET  /sse               — Server-Sent Events stream
"""

import os
import json
import time
import asyncio
import threading
import logging
from pathlib import Path

from flask import Flask, request, Response, jsonify, send_from_directory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
ORCHESTRATOR_PORT = int(os.getenv("ORCHESTRATOR_PORT", "8000"))

try:
    import redis as redis_lib
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False

app = Flask(__name__, static_folder="../frontend", static_url_path="/static")

# --- Redis client ---
redis_client = None
if HAS_REDIS:
    try:
        redis_client = redis_lib.from_url(REDIS_URL, decode_responses=True)
        redis_client.ping()
        logger.info("Redis connected: %s", REDIS_URL)
    except Exception as exc:
        logger.warning("Redis unavailable: %s", exc)
        redis_client = None

# --- Agent endpoints ---
AGENT_ENDPOINTS = {
    "openhands": os.getenv("OPENHANDS_URL", "http://localhost:3001"),
    "aider": os.getenv("AIDER_URL", "http://localhost:3002"),
    "bolt": os.getenv("BOLT_URL", "http://localhost:3003"),
    "replit": os.getenv("REPLIT_URL", "http://localhost:3004"),
}

AGENT_CAPABILITIES = {
    "openhands": ["AUTONOMOUS_EXECUTION", "CODE_REVIEW", "DEBUGGING"],
    "aider": ["PRECISION_EDITING", "REFACTORING", "BUG_FIXING"],
    "bolt": ["APP_GENERATION", "UI_SCAFFOLDING", "PROTOTYPING"],
    "replit": ["RUNTIME_EXECUTION", "TESTING", "VERIFICATION"],
}


def _publish_event(channel: str, data: dict) -> None:
    """Publish event to Redis pub/sub."""
    if redis_client:
        try:
            redis_client.publish(channel, json.dumps(data, default=str))
        except Exception as exc:
            logger.error("Redis publish failed: %s", exc)


# --- Routes ---

@app.route("/")
def index():
    """Serve the frontend index.html."""
    frontend_path = Path(__file__).parent.parent / "frontend"
    index_file = frontend_path / "index.html"
    if index_file.exists():
        return send_from_directory(str(frontend_path), "index.html")
    return jsonify({"name": "AI Engineering OS", "version": "7.1.0", "status": "running"})


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "redis": redis_client is not None,
        "agents": list(AGENT_ENDPOINTS.keys()),
        "version": "7.1.0",
    })


@app.route("/agents/status")
def agents_status():
    """Get status of all agents."""
    import httpx

    async def check_all():
        results = {}
        for agent_id, endpoint in AGENT_ENDPOINTS.items():
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(f"{endpoint}/health")
                    results[agent_id] = {
                        "status": "healthy" if resp.status_code < 500 else "unhealthy",
                        "endpoint": endpoint,
                        "capabilities": AGENT_CAPABILITIES.get(agent_id, []),
                        "offline": False,
                    }
            except Exception:
                results[agent_id] = {
                    "status": "offline",
                    "endpoint": endpoint,
                    "capabilities": AGENT_CAPABILITIES.get(agent_id, []),
                    "offline": True,
                }
        return results

    try:
        loop = asyncio.new_event_loop()
        results = loop.run_until_complete(check_all())
        loop.close()
    except RuntimeError:
        results = {
            agent_id: {"status": "unknown", "endpoint": ep, "capabilities": AGENT_CAPABILITIES.get(agent_id, []), "offline": True}
            for agent_id, ep in AGENT_ENDPOINTS.items()
        }

    return jsonify({"agents": results})


@app.route("/workflows/<workflow_type>", methods=["POST"])
def dispatch_workflow(workflow_type):
    """Dispatch a new workflow."""
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", data.get("goal", ""))

    if not prompt:
        return jsonify({"error": "No prompt provided"}), 400

    workflow_id = f"wf_{int(time.time())}_{hash(prompt) % 10000}"

    _publish_event("orchestrator:events", {
        "event": "workflow:started",
        "workflow_id": workflow_id,
        "type": workflow_type,
        "goal": prompt,
        "timestamp": time.time(),
    })

    # Try to use the workflow engine if available
    try:
        from orchestrator.workflow_engine import WorkflowEngine
        from orchestrator.router import Router

        router = Router()
        engine = WorkflowEngine(router=router)
        result = engine.run_workflow({
            "id": workflow_id,
            "type": workflow_type,
            "prompt": prompt,
        })
        if isinstance(result, dict):
            result.setdefault("id", workflow_id)
            return jsonify(result)
    except Exception as exc:
        logger.warning("WorkflowEngine not available: %s", exc)

    return jsonify({
        "id": workflow_id,
        "status": "queued",
        "type": workflow_type,
        "goal": prompt,
        "message": "Workflow dispatched",
    })


@app.route("/workflows/<workflow_id>/status")
def workflow_status(workflow_id):
    """Get workflow status."""
    # Try state store
    try:
        from core.state.state_store import StateStore
        store = StateStore()
        state = store.load_workflow_state(workflow_id)
        if state:
            return jsonify(state)
    except Exception:
        pass

    return jsonify({"id": workflow_id, "status": "unknown"})


@app.route("/sse")
def sse_stream():
    """Server-Sent Events stream for real-time updates."""
    def event_stream():
        # Send initial connection event
        yield f"event: connected\ndata: {json.dumps({'status': 'connected'})}\n\n"

        if redis_client is None:
            # No Redis — send periodic heartbeat
            while True:
                yield f"event: heartbeat\ndata: {json.dumps({'timestamp': time.time()})}\n\n"
                time.sleep(15)
            return

        p = redis_client.pubsub(ignore_subscribe_messages=True)
        p.subscribe("orchestrator:events", "agent:planner:out", "agent:verifier:out")
        logger.info("SSE subscriber connected")

        for msg in p.listen():
            if msg is None:
                continue
            data = msg.get("data")
            if isinstance(data, bytes):
                try:
                    data = data.decode()
                except Exception:
                    continue

            # Try to parse and re-format as typed event
            try:
                parsed = json.loads(data)
                event_type = parsed.get("event", "message")
                yield f"event: {event_type}\ndata: {json.dumps(parsed)}\n\n"
            except (json.JSONDecodeError, TypeError):
                yield f"data: {data}\n\n"

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        },
    )


def main():
    """Run the orchestrator server."""
    # Initialize database
    try:
        from database.session import init_db
        init_db()
        logger.info("Database initialized")
    except Exception as exc:
        logger.warning("Database init failed: %s", exc)

    app.run(host="0.0.0.0", port=ORCHESTRATOR_PORT, threaded=True)


if __name__ == "__main__":
    main()
