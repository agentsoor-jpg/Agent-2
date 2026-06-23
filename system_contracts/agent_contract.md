# Agent Contract — Unified Agent Interface

This document defines the formal contract that **every agent** in the AI Engineering OS must fulfill. The contract has two parts: a **declarative** part (data shapes) and a **behavioral** part (methods that must be implemented).

## 1. Behavioral Contract

Every agent MUST extend `BaseAgent` (defined in `agents/base_agent.py`) and implement the following methods:

### `execute(task: dict, context: dict) -> dict`

Perform the task described by `task` using the provided `context`.

**Parameters**:

| Parameter | Type | Description |
|-----------|------|-------------|
| `task` | dict | The task to execute. See [Task Input](#2-task-input) below. |
| `context` | dict | Compiled context: files, decisions, memory items, trimmed to the agent's token limit. |

**Returns**: A dict conforming to [Agent Response](#3-agent-response) below.

**Contract**:
- MUST NOT raise an exception for expected failures (agent offline, timeout, HTTP error). Instead, return a response with `status: "offline"`, `"timeout"`, or `"error"`.
- MUST set `self.status = "busy"` before starting and `"idle"` after completing (use `_set_busy()` / `_set_idle()`).
- MUST respect the `timeout` field in the task. If the agent's HTTP call exceeds the timeout, return `status: "timeout"`.
- MUST increment `self.task_count` on every execution attempt.
- MUST increment `self.error_count` on every failure.

### `health_check() -> bool`

Probe the agent's `/health` endpoint to determine if it is alive.

**Contract**:
- MUST return `True` if the agent responds with HTTP < 500, `False` otherwise.
- MUST set `self.healthy` to the result.
- MUST set `self.last_health_check` to the current Unix timestamp.
- MUST complete within 5 seconds.

### `get_status() -> dict`

Return the agent's current status.

**Contract**:
- MUST return a dict with all fields defined in [Agent Status](#4-agent-status) below.
- MUST NOT block (this is a synchronous read of in-memory state).

## 2. Task Input

The `task` dict passed to `execute()` has the following structure:

```yaml
id: string (UUID)              # Unique task identifier
workflow_id: string            # Parent workflow ID
action: string                 # Action to perform (see Action Catalog below)
payload: object                # Action-specific payload
context: object                # Compiled context (files, decisions, etc.)
dependencies: list             # Task IDs that must complete first
timeout: integer               # Timeout in seconds (default: 300)
max_retries: integer           # Maximum retry attempts (default: 2)
attempt: integer               # Current attempt number (0-indexed)
fallback: string | null        # Fallback agent ID
```

### Action Catalog

Each agent supports a specific set of actions:

| Agent | Allowed Actions |
|-------|----------------|
| **openhands** | `analyze`, `diagnose`, `review`, `execute`, `debug` |
| **aider** | `edit`, `refactor`, `fix`, `patch` |
| **bolt** | `scaffold`, `generate`, `prototype` |
| **replit** | `test`, `verify`, `run`, `preview` |

**Contract**: An agent MUST reject actions outside its allowed set by returning a response with `status: "error"` and a descriptive `error` message.

## 3. Agent Response

Every `execute()` call MUST return a dict with the following structure:

```json
{
  "task_id": "uuid-string",
  "agent_id": "openhands",
  "status": "success",
  "duration_s": 12.5,
  "modified_files": ["main.py", "models.py"],
  "summary": "Human-readable summary of what was done",
  "next_actions": ["test"],
  "artifacts": [
    {"type": "test_results", "passed": 8, "failed": 0}
  ],
  "error": null
}
```

### Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `task_id` | string | ✅ | The task ID from the input |
| `agent_id` | string | ✅ | This agent's ID |
| `status` | string | ✅ | One of: `success`, `error`, `timeout`, `offline`, `skipped` |
| `duration_s` | number | ❌ | Wall-clock duration in seconds |
| `modified_files` | string[] | ❌ | List of file paths created or modified (empty if none) |
| `summary` | string | ❌ | Human-readable summary |
| `next_actions` | string[] | ❌ | Suggested follow-up actions |
| `artifacts` | object[] | ❌ | Structured output (test results, review reports, etc.) |
| `error` | string\|null | ❌ | Error message (required when status is not `success`) |

### Status Values

| Status | Meaning | Retry? | Fallback? |
|--------|---------|--------|-----------|
| `success` | Task completed successfully | No | No |
| `error` | Agent encountered an error | Yes (up to `max_retries`) | Yes |
| `timeout` | Task exceeded the timeout | Yes (up to `max_retries`) | Yes |
| `offline` | Agent is not reachable | Yes (up to `max_retries`) | Yes |
| `skipped` | Task was skipped (e.g., not applicable) | No | No |

## 4. Agent Status

The `get_status()` method MUST return:

```json
{
  "agent_id": "openhands",
  "endpoint": "http://openhands:3001",
  "capabilities": ["AUTONOMOUS_EXECUTION", "CODE_REVIEW", "DEBUGGING"],
  "status": "idle",
  "healthy": true,
  "task_count": 15,
  "error_count": 2,
  "current_task": "task-uuid-or-null",
  "last_health_check": 1705320000.0
}
```

## 5. Capabilities and Boundaries

Each agent has strict boundaries that MUST NOT be violated:

| Agent | Can Create Files | Can Edit Existing | Max Concurrent |
|-------|:-:|:-:|:-:|
| **openhands** | ✅ | ✅ | 1 |
| **aider** | ❌ | ✅ | 2 |
| **bolt** | ✅ | ❌ | 1 |
| **replit** | ❌ | ❌ | 2 |

**Contract**:
- An agent that cannot create files MUST return `status: "error"` if asked to create a new file.
- An agent that cannot edit existing files MUST return `status: "error"` if asked to modify an existing file.
- The orchestrator enforces these boundaries via the `FileLock` mechanism, but agents MUST also self-enforce.

## 6. Health Endpoint

Every agent container MUST expose a `GET /health` endpoint:

**Response** (`200 OK`):
```json
{
  "status": "ok",
  "agent_id": "openhands",
  "version": "1.0.0"
}
```

**Contract**:
- MUST respond within 5 seconds
- MUST return HTTP < 500 when healthy
- MUST return HTTP >= 500 when unhealthy (or not respond at all)

## 7. Execution Endpoint

Every agent container MUST expose a `POST /execute` endpoint:

**Request**:
```json
{
  "task_id": "uuid",
  "action": "scaffold",
  "payload": {},
  "context": {}
}
```

**Response**: Same as [Agent Response](#3-agent-response).

**Contract**:
- MUST accept the request body as JSON
- MUST return the response as JSON
- MUST handle timeouts gracefully (return `status: "timeout"` if the internal operation exceeds the client's timeout)

## 8. Error Handling

Agents MUST handle the following error scenarios without crashing:

| Scenario | Response Status | Error Message |
|----------|----------------|---------------|
| Agent container not reachable | `offline` | `"Agent not reachable at port {port}"` |
| HTTP request times out | `timeout` | `"Agent timed out after {N}s"` |
| Agent returns HTTP error | `offline` | `"Agent returned HTTP {status}"` |
| Invalid action for this agent | `error` | `"Action '{action}' not supported by agent '{agent_id}'"` |
| Internal agent error | `error` | Description of the error |

**Contract**:
- The adapter (in `agents/{name}/adapter.py`) MUST catch all exceptions and convert them to appropriate response dicts
- The adapter MUST NEVER propagate exceptions to the orchestrator
- The adapter MUST log the error before returning

## 9. Fallback Behavior

When an agent fails and a fallback is specified:

1. The orchestrator retries the primary agent up to `max_retries` times
2. If all retries fail, the orchestrator dispatches the same task to the fallback agent
3. The fallback agent receives the same `task` and `context`
4. The fallback result is marked with `_fell_back_from: "{primary_agent_id}"`

**Contract**: Agents do not need to implement fallback logic themselves — the orchestrator handles it. Agents only need to execute the task they are given.

## 10. Context Contract

The `context` dict passed to `execute()` has the following structure:

```json
{
  "workflow_id": "uuid",
  "requirements": "Build a REST API with FastAPI",
  "files": {
    "main.py": "file content...",
    "models.py": "file content..."
  },
  "decisions": [
    {"decision": "Use FastAPI", "rationale": "User requested it", "at": 1705320000.0}
  ],
  "phases_completed": ["context", "plan"],
  "errors": [],
  "_trimmed": false
}
```

**Contract**:
- The context MAY be trimmed by the orchestrator to fit the agent's token limit
- If trimmed, `_trimmed: true` is set and some files may be omitted
- Agents MUST handle missing files gracefully (they may need to request them)
- Agents MUST NOT modify the context dict (it is shared across steps)
