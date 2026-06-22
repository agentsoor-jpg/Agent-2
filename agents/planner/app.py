"""Planner agent process: HTTP endpoint and Redis subscription to run tasks."""
import os
import json
import threading
from flask import Flask, request, jsonify
import redis
from loguru import logger

app = Flask(__name__)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
CLIENT = redis.from_url(REDIS_URL)


def process_task(payload: dict):
    logger.info(f"Planner processing payload: {payload}")
    # placeholder planning logic
    plan = {"plan": f"Plan for {payload}"}
    # publish result
    CLIENT.publish("agent:planner:out", json.dumps({"input": payload, "result": plan}))
    return plan


@app.route('/task', methods=['POST'])
def task():
    payload = request.get_json() or {}
    result = process_task(payload)
    return jsonify({"status": "ok", "result": result})


def redis_listener():
    pubsub = CLIENT.pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe('agent:planner:in')
    logger.info('Planner subscribed to agent:planner:in')
    for msg in pubsub.listen():
        if msg is None:
            continue
        data = msg.get('data')
        if isinstance(data, bytes):
            try:
                payload = json.loads(data.decode())
            except Exception:
                payload = data.decode()
        else:
            payload = data
        try:
            process_task(payload)
        except Exception as e:
            logger.exception('Error processing task')


if __name__ == '__main__':
    t = threading.Thread(target=redis_listener, daemon=True)
    t.start()
    app.run(host='0.0.0.0', port=int(os.getenv('PLANNER_PORT', 4001)))
