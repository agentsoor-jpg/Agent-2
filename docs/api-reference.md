# API Reference — AI Engineering OS Orchestrator

**Base URL**: `http://localhost:8000` (or the `ORCHESTRATOR_PORT` you configure)

**Content-Type**: `application/json` for all request and response bodies.

**Authentication**: Optional Bearer token via `AGENT_TOKEN` environment variable. If set, include `Authorization: Bearer <token>` in requests.

---

## Endpoints

### `GET /`

Serves the frontend dashboard (`frontend/index.html`).

**Response**: HTML page.

---

### `GET /health`

Health check endpoint. Returns the orchestrator's status and per-agent health.

**Request**: No parameters.

**Response** (`200 OK`):
```json
{
  "status": "ok",
  "version": "1.0.0",
  "agents": {
    "openhands": {
      "agent_id": "openhands",
      "endpoint": "http://openhands:3001",
      "capabilities": ["AUTONOMOUS_EXECUTION", "CODE_REVIEW", "DEBUGGING"],
      "status": "idle",
      "healthy": true,
      "task_count": 0,
      "error_count": 0,
      "current_task": null,
      "last_health_check": 1705320000.0
    },
    "aider": {
      "agent_id": "aider",
      "endpoint": "http://aider:3002",
      "capabilities": ["EDIT", "REFACTOR", "FIX", "PATCH"],
      "status": "idle",
      "healthy": true,
      "task_count": 0,
      "error_count": 0,
      "current_task": null,
      "last_health_check": 1705320000.0
    },
    "bolt": { "...": "..." },
    "replit": { "...": "..." }
  }
}
```

**Fields**:

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | `"ok"` if orchestrator is running, `"degraded"` if any agent is unhealthy |
| `version` | string | Orchestrator version |
| `agents` | object | Map of agent ID → agent status object |
| `agents.{id}.healthy` | boolean | Whether the agent responded to its `/health` endpoint |
| `agents.{id}.status` | string | `"idle"` or `"busy"` |
| `agents.{id}.task_count` | integer | Total tasks dispatched to this agent |
| `agents.{id}.error_count` | integer | Total failed tasks for this agent |
| `agents.{id}.current_task` | string\|null | Task ID currently being executed, or `null` if idle |

---

### `POST /dispatch`

Dispatch a workflow to the orchestrator. This is the primary entry point for executing multi-step development tasks.

**Request Body** (`WorkflowRequest`):

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `type` | string | ✅ | — | Workflow type. One of: `full-app-generation`, `refactoring`, `bug-fixing`, `prototyping`, `code-review` |
| `requirements` | string | ❌ | `""` | Natural-language description of the goal |
| `stack` | string | ❌ | `""` | Target technology stack (e.g., `"python fastapi"`) |
| `mode` | string | ❌ | `"safe"` | Execution mode: `safe`, `fast`, or `strict` |
| `payload` | object | ❌ | `{}` | Free-form payload for workflow-specific data |
| `files` | object | ❌ | `{}` | Map of file-path → file-content to seed the workflow |

**Example Request**:
```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "full-app-generation",
    "requirements": "Build a REST API with FastAPI that manages a todo list with CRUD endpoints",
    "stack": "python fastapi",
    "mode": "safe"
  }'
```

**Response** (`200 OK` — `WorkflowResponse`):
```json
{
  "success": true,
  "workflow_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "workflow_type": "full-app-generation",
  "steps_completed": 5,
  "results": [
    {
      "task_id": "task-uuid-1",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 12.5,
      "modified_files": [],
      "summary": "Analyzed requirements. Recommended FastAPI + SQLAlchemy + Pydantic stack.",
      "next_actions": ["scaffold"],
      "artifacts": [{"type": "analysis", "stack": "fastapi"}]
    },
    {
      "task_id": "task-uuid-2",
      "agent_id": "bolt",
      "status": "success",
      "duration_s": 45.2,
      "modified_files": ["main.py", "models.py", "database.py", "requirements.txt"],
      "summary": "Scaffolded FastAPI project with 4 files.",
      "next_actions": ["edit"],
      "artifacts": []
    },
    {
      "task_id": "task-uuid-3",
      "agent_id": "aider",
      "status": "success",
      "duration_s": 28.7,
      "modified_files": ["main.py", "models.py"],
      "summary": "Implemented CRUD endpoints for Todo model.",
      "next_actions": ["test"],
      "artifacts": []
    },
    {
      "task_id": "task-uuid-4",
      "agent_id": "replit",
      "status": "success",
      "duration_s": 15.3,
      "modified_files": [],
      "summary": "All 8 tests passed.",
      "next_actions": ["review"],
      "artifacts": [{"type": "test_results", "passed": 8, "failed": 0}]
    },
    {
      "task_id": "task-uuid-5",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 22.1,
      "modified_files": [],
      "summary": "Code review complete. No critical issues found.",
      "next_actions": [],
      "artifacts": [{"type": "review", "issues": [], "score": 8.5}]
    }
  ]
}
```

**Error Response** (`400 Bad Request` — `ErrorResponse`):
```json
{
  "error": "Invalid workflow type 'invalid-type'. Must be one of: bug-fixing, code-review, full-app-generation, prototyping, refactoring",
  "error_code": "VALIDATION_ERROR",
  "timestamp": "2024-01-15T14:30:00.000000+00:00"
}
```

**Error Response** (`500 Internal Server Error`):
```json
{
  "error": "Workflow failed at step 2: Agent bolt timed out after 300s",
  "error_code": "WORKFLOW_FAILED",
  "details": {
    "workflow_id": "a1b2c3d4-...",
    "failed_step": 2,
    "agent": "bolt",
    "action": "scaffold"
  },
  "timestamp": "2024-01-15T14:35:00.000000+00:00"
}
```

---

### `GET /sse`

Server-Sent Events stream for real-time workflow progress. Subscribes to Redis Pub/Sub channels and streams events to the client.

**Request**: No parameters. This is a long-lived connection.

**Response**: `text/event-stream` — each event is formatted as:

```
data: {"event_type": "workflow_started", "workflow_id": "...", "type": "full-app-generation", ...}

data: {"event_type": "step_progress", "message": "Phase 1/5: openhands → analyze", "step": 0, ...}

data: {"event_type": "agent_completed", "agent": "openhands", "status": "success", ...}
```

**Event Types**:

| Event Type | Trigger | Key Fields |
|------------|---------|------------|
| `workflow_started` | Workflow begins execution | `workflow_id`, `type`, `phases`, `steps`, `complexity` |
| `step_progress` | Before each step | `message`, `step`, `total`, `percent` |
| `agent_started` | Agent begins a task | `agent`, `action`, `step`, `task_id` |
| `agent_completed` | Agent finishes successfully | `agent`, `action`, `step`, `status`, `duration_s`, `files`, `summary` |
| `agent_failed` | Agent fails or times out | `agent`, `action`, `step`, `status`, `duration_s`, `summary` |
| `workflow_completed` | All steps finish | `workflow_id`, `steps_completed`, `duration_s` |
| `workflow_failed` | Workflow aborts on error | `workflow_id`, `error`, `step` |

**Client Example** (JavaScript):
```javascript
const eventSource = new EventSource('http://localhost:8000/sse');
eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(`[${data.event_type}]`, data);
  if (data.event_type === 'workflow_completed') {
    eventSource.close();
  }
};
```

---

### `GET /workflows`

List all workflow executions (active and historical).

**Request**: No parameters.

**Response** (`200 OK`):
```json
[
  {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "type": "full-app-generation",
    "status": "completed",
    "payload": {"requirements": "Build a REST API..."},
    "steps": 5,
    "results": ["..."],
    "complexity": "medium",
    "created_at": 1705320000.0,
    "updated_at": 1705320123.5
  }
]
```

---

### `GET /workflows/{workflow_id}`

Get the status of a specific workflow.

**Path Parameters**:

| Parameter | Type | Description |
|-----------|------|-------------|
| `workflow_id` | string (UUID) | The workflow ID returned by `POST /dispatch` |

**Response** (`200 OK`):
```json
{
  "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "type": "full-app-generation",
  "status": "running",
  "payload": {
    "requirements": "Build a REST API with FastAPI",
    "stack": "python fastapi",
    "mode": "safe"
  },
  "steps": [
    {"agent": "openhands", "action": "analyze", "timeout": 120},
    {"agent": "bolt", "action": "scaffold", "timeout": 300, "fallback": "openhands"},
    {"agent": "aider", "action": "edit", "timeout": 300, "fallback": "openhands"},
    {"agent": "replit", "action": "test", "timeout": 120},
    {"agent": "openhands", "action": "review", "timeout": 120}
  ],
  "phases": ["context", "plan", "execute", "verify", "learn"],
  "results": [
    {"task_id": "...", "agent_id": "openhands", "status": "success", "...": "..."}
  ],
  "complexity": "medium",
  "created_at": 1705320000.0,
  "updated_at": 1705320060.0
}
```

**Response** (`404 Not Found`):
```json
{
  "error": "Workflow not found: invalid-uuid",
  "error_code": "NOT_FOUND",
  "timestamp": "2024-01-15T14:30:00.000000+00:00"
}
```

---

### `GET /agents/status`

Get the health and status of all registered agents.

**Response** (`200 OK`):
```json
{
  "openhands": {
    "agent_id": "openhands",
    "endpoint": "http://openhands:3001",
    "capabilities": ["AUTONOMOUS_EXECUTION", "CODE_REVIEW", "DEBUGGING"],
    "status": "idle",
    "healthy": true,
    "task_count": 15,
    "error_count": 2,
    "current_task": null,
    "last_health_check": 1705320000.0
  },
  "aider": { "...": "..." },
  "bolt": { "...": "..." },
  "replit": { "...": "..." }
}
```

---

### `GET /file-locks`

Get the current file ownership map. Shows which agent currently owns which file (for debugging concurrency issues).

**Response** (`200 OK`):
```json
{
  "main.py": "aider",
  "models.py": "aider",
  "test_main.py": "replit"
}
```

---

### `GET /queue`

Get the current task queue size.

**Response** (`200 OK`):
```json
{
  "queue_size": 3
}
```

---

## Data Models

### WorkflowRequest

```json
{
  "type": "full-app-generation",
  "requirements": "Build a REST API with FastAPI that manages a todo list",
  "stack": "python fastapi",
  "mode": "safe",
  "payload": {},
  "files": {}
}
```

### TaskRequest

```json
{
  "id": "uuid-string",
  "workflow_id": "parent-workflow-uuid",
  "action": "scaffold",
  "agent": "bolt",
  "payload": {"requirements": "..."},
  "context": {"files": {}, "decisions": []},
  "dependencies": ["task-id-1"],
  "timeout": 300,
  "max_retries": 2,
  "fallback": "openhands"
}
```

### AgentResponse

```json
{
  "task_id": "uuid-string",
  "agent_id": "bolt",
  "status": "success",
  "duration_s": 45.2,
  "modified_files": ["main.py", "models.py"],
  "summary": "Scaffolded FastAPI project with 4 files.",
  "next_actions": ["edit"],
  "artifacts": [],
  "error": null
}
```

### ErrorResponse

```json
{
  "error": "Human-readable error message",
  "error_code": "VALIDATION_ERROR",
  "details": {"field": "type", "issue": "invalid value"},
  "request_id": "correlation-uuid",
  "timestamp": "2024-01-15T14:30:00.000000+00:00"
}
```

---

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 400 | Request body failed validation |
| `NOT_FOUND` | 404 | Requested resource (workflow, task) does not exist |
| `AGENT_UNAVAILABLE` | 503 | All agents for a task type are unhealthy |
| `WORKFLOW_FAILED` | 500 | Workflow execution failed at a step |
| `TIMEOUT` | 504 | A step exceeded its timeout and no fallback succeeded |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

---

## Rate Limiting

The orchestrator does not currently implement rate limiting. For production deployments, place a reverse proxy (nginx, Caddy) in front with appropriate rate limits.

---

## CORS

The orchestrator sets `Access-Control-Allow-Origin: *` on all API responses. For production, restrict this to your frontend's origin.
