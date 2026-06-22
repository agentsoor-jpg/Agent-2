"""Verifier agent: simple checks and Redis subscription."""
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
    logger.info(f"Verifier processing payload: {payload}")
    # placeholder verification logic
    result = {"verified": True, "notes": "All good"}
    CLIENT.publish("agent:verifier:out", json.dumps({"input": payload, "result": result}))
    return result


@app.route('/task', methods=['POST'])
def task():
    payload = request.get_json() or {}
    result = process_task(payload)
    return jsonify({"status": "ok", "result": result})


def redis_listener():
    pubsub = CLIENT.pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe('agent:verifier:in')
    logger.info('Verifier subscribed to agent:verifier:in')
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
    app.run(host='0.0.0.0', port=int(os.getenv('VERIFIER_PORT', 4002)))
