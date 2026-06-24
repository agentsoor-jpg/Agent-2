# OpenHands Agent Stub - Stage 1
# Will be expanded in later stages

import os
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/health')
def health():
    return jsonify({"status": "healthy", "agent": "openhands", "capabilities": ["autonomous_execution", "code_review"]})

@app.route('/execute', methods=['POST'])
def execute():
    data = request.get_json()
    # TODO: Implement real OpenHands logic in Stage 4
    return jsonify({"status": "queued", "task": data.get('task')})

if __name__ == '__main__':
    port = int(os.getenv('AGENT_PORT', 3001))
    app.run(host='0.0.0.0', port=port)
