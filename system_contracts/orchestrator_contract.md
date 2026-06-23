# Orchestrator Contract

This document defines the formal contract for the **orchestrator service** — the central component that receives user requests, plans workflows, routes tasks to agents, manages execution, and returns results.

## Service Identity

| Property | Value |
|----------|-------|
| **Name** | `orchestrator` |
| **Port** | `8000` (configurable via `ORCHESTRATOR_PORT`) |
| **Framework** | Flask |
| **Protocol** | HTTP/1.1 + Server-Sent Events (SSE) |
| **Dependencies** | Redis (Pub/Sub event bus), agent containers |

## Responsibilities

The orchestrator MUST:

1. **Accept workflow requests** via `POST /dispatch` and validate them against the `WorkflowRequest` schema
2. **Resolve task dependencies** using topological sort before execution
3. **Route tasks to the correct agent** based on task type and complexity analysis
4. **Compile and trim context** to fit each agent's token limit before dispatch
5. **Enforce file ownership** — only one agent may edit a file at a time
6. **Handle failures** via retry with exponential backoff and fallback to secondary agents
7. **Broadcast events** via Redis Pub/Sub for real-time SSE streaming
8. **Persist state** to `state/workflows.json` so workflows survive restarts
9. **Run completeness checks** after all steps complete
10. **Record outcomes** in project history for learning

The orchestrator MUST NOT:

- Execute code directly (that is an agent's job)
- Modify files (that is an agent's job)
- Make decisions about *what* to build (it follows the workflow policy)
- Hold state in memory without persisting to disk

## API Surface

### `POST /dispatch`

**Request**: `WorkflowRequest` (see `shared/models/__init__.py`)

```json
{
  "type": "full-app-generation",
  "requirements": "Build a REST API with FastAPI",
  "stack": "python fastapi",
  "mode": "safe",
  "payload": {},
  "files": {}
}
```

**Response**: `WorkflowResponse`

```json
{
  "success": true,
  "workflow_id": "uuid",
  "workflow_type": "full-app-generation",
  "steps_completed": 5,
  "results": [],
  "error": null
}
```

**Contract**:
- MUST return `400` if the request body fails validation
- MUST return `200` with `success: false` if a workflow step fails (not `500`)
- MUST return `500` only for unexpected internal errors
- MUST assign a UUID `workflow_id` to every dispatched workflow
- MUST persist the workflow state before returning

### `GET /sse`

**Response**: `text/event-stream`

**Contract**:
- MUST stream events as `data: {json}\n\n`
- MUST subscribe to Redis channels: `agent:planner:out`, `agent:verifier:out`, `orchestrator:events`
- MUST keep the connection open indefinitely
- MUST ignore subscribe confirmation messages

### `GET /workflows`

**Response**: Array of workflow summaries

**Contract**:
- MUST return all workflows (active and historical)
- MUST be sorted by `created_at` descending

### `GET /workflows/{workflow_id}`

**Response**: Full workflow record or `404`

**Contract**:
- MUST return `404` if the workflow ID does not exist
- MUST include the current `status`, `results`, and `steps`

### `GET /agents/status`

**Response**: Map of agent ID → agent status

**Contract**:
- MUST probe each agent's `/health` endpoint
- MUST return within 5 seconds (per-agent timeout)
- MUST set `healthy: false` if an agent does not respond

### `GET /file-locks`

**Response**: Map of file path → agent ID

**Contract**:
- MUST return the current file ownership state
- MUST reflect only active locks (released locks are removed)

### `GET /queue`

**Response**: `{"queue_size": N}`

## Workflow Lifecycle

```
                    ┌─────────┐
                    │ PENDING │
                    └────┬────┘
                         │ dispatch_workflow()
                         ▼
                    ┌─────────┐
              ┌─────│ RUNNING │─────┐
              │     └─────────┘     │
              │ step fails         │ all steps complete
              │ + no fallback       │
              ▼                     ▼
        ┌─────────┐           ┌───────────┐
        │ FAILED  │           │ COMPLETED │
        └─────────┘           └───────────┘
```

### State Transitions

| From | To | Trigger |
|------|----|---------|
| PENDING | RUNNING | `dispatch_workflow()` called |
| RUNNING | COMPLETED | All steps succeed |
| RUNNING | FAILED | A step fails and `on_failure: stop` |
| RUNNING | INTERRUPTED | Process restart detected via state file |

**Contract**: The orchestrator MUST mark running workflows as `INTERRUPTED` on restart (detected by reading `state/workflows.json`).

## Routing Rules

The orchestrator routes tasks based on **task type** and **complexity**:

| Task Type | Default Agent | Complexity Override |
|-----------|---------------|---------------------|
| `app_scaffolding` | bolt | — |
| `ui_generation` | bolt | — |
| `prototyping` | bolt | — |
| `file_editing` | aider | low complexity → aider; high → openhands |
| `refactoring` | aider | high complexity → openhands |
| `bug_fixing` | aider | high complexity → openhands |
| `code_execution` | replit | — |
| `testing` | replit | — |
| `verification` | replit | — |
| `autonomous_execution` | openhands | — |
| `debugging` | openhands | — |
| `code_review` | openhands | — |
| `analysis` | openhands | — |

### Complexity Estimation

Complexity is estimated from the requirements text:

- **High**: Contains keywords like "architecture", "refactor", "redesign", "migrate", "integrate", "review" OR word count > 100
- **Low**: Contains keywords like "fix", "rename", "typo", "comment", "format", "lint"
- **Medium**: Everything else

## Fallback Chain

When an agent fails (status `error`, `timeout`, or `offline`), the orchestrator follows the fallback chain:

```
bolt   → aider   → openhands
aider  → openhands
replit → openhands
openhands → (terminal — no fallback)
```

**Contract**:
- MUST retry the same agent up to `max_retries` times with exponential backoff (`2^attempt` seconds)
- MUST fall back to the secondary agent only after retries are exhausted
- MUST emit a `step_progress` event when falling back
- MUST record which agent was the fallback in the result (`_fell_back_from` field)

## Context Trimming

Each agent has a context character limit:

| Agent | Context Limit (chars) |
|-------|----------------------|
| openhands | 60,000 |
| aider | 30,000 |
| bolt | 20,000 |
| replit | 10,000 |

**Contract**:
- MUST trim context before dispatching to each agent
- MUST drop files that exceed the limit (prioritized by relevance)
- MUST set `_trimmed: true` in the context when trimming occurs
- MUST never send a context larger than the agent's limit

## Concurrency Control

| Agent | Max Concurrent Tasks |
|-------|---------------------|
| openhands | 1 |
| aider | 2 |
| bolt | 1 |
| replit | 2 |

**Contract**:
- MUST enforce per-agent concurrency limits via semaphores
- MUST queue tasks that exceed the concurrency limit
- MUST release the semaphore when a task completes, times out, or errors

## Event Contract

The orchestrator MUST emit the following events via Redis Pub/Sub:

| Event | Channel | When |
|-------|---------|------|
| `workflow_started` | `orchestrator:events` | Workflow begins |
| `step_progress` | `orchestrator:events` | Before each step |
| `agent_started` | `orchestrator:events` | Agent begins a task |
| `agent_completed` | `orchestrator:events` | Agent succeeds |
| `agent_failed` | `orchestrator:events` | Agent fails or times out |
| `workflow_completed` | `orchestrator:events` | All steps finish |
| `workflow_failed` | `orchestrator:events` | Workflow aborts |

See [`event_schema.md`](./event_schema.md) for the full event payload format.

## Persistence Contract

The orchestrator MUST persist workflow state to `state/workflows.json`:

- After creating a new workflow
- After each step completes
- After workflow completion or failure
- On any status change

**Contract**:
- MUST use atomic writes (write to temp file, then rename)
- MUST mark running workflows as `INTERRUPTED` on restart
- MUST not lose state on crash (atomic write guarantee)

## Error Handling

| Scenario | HTTP Status | Error Code |
|----------|-------------|------------|
| Invalid request body | 400 | `VALIDATION_ERROR` |
| Workflow not found | 404 | `NOT_FOUND` |
| All agents unhealthy | 503 | `AGENT_UNAVAILABLE` |
| Workflow step failed | 200 (with `success: false`) | `WORKFLOW_FAILED` |
| Step timeout (no fallback succeeded) | 200 (with `success: false`) | `TIMEOUT` |
| Unexpected error | 500 | `INTERNAL_ERROR` |

**Contract**:
- MUST return a structured `ErrorResponse` for all errors
- MUST include a human-readable `error` message
- MUST include an ISO-8601 `timestamp`
- SHOULD include a `request_id` for tracing
