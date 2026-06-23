"""Orchestrator web app: endpoints to dispatch workflows and SSE streaming from Redis."""
import os
import json
import time
from threading import Thread
from flask import Flask, request, Response, jsonify, send_from_directory
from loguru import logger
import redis
from orchestrator.workflow_engine import WorkflowEngine
from orchestrator.router import Router
from infra.redis_pubsub import RedisPubSub

app = Flask(__name__, static_folder='../frontend', static_url_path='/')
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')

router = Router()
pubsub = RedisPubSub(REDIS_URL)
engine = WorkflowEngine(router=router, pubsub=pubsub)
client = redis.from_url(REDIS_URL)


@app.route('/')
def index():
    return send_from_directory('../frontend', 'index.html')


@app.route('/dispatch', methods=['POST'])
def dispatch():
    workflow = request.get_json()
    if not workflow:
        return jsonify({'error': 'no workflow provided'}), 400
    result = engine.run_workflow(workflow)
    return jsonify(result)


@app.route('/sse')
def sse_stream():
    def event_stream():
        p = client.pubsub(ignore_subscribe_messages=True)
        p.subscribe('agent:planner:out', 'agent:verifier:out', 'orchestrator:events')
        logger.info('SSE subscriber connected')
        for msg in p.listen():
            if msg is None:
                continue
            data = msg.get('data')
            if isinstance(data, bytes):
                try:
                    data = data.decode()
                except Exception:
                    pass
            yield f'data: {data}\n\n'
    return Response(event_stream(), mimetype='text/event-stream')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('ORCHESTRATOR_PORT', 3001)))
