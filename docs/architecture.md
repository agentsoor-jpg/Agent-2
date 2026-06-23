# Architecture — AI Engineering OS

## Overview

The AI Engineering OS is a **hybrid multi-agent orchestration system** for AI-driven software engineering. It sits above a set of heterogeneous AI agent containers (OpenHands, Aider, Bolt, Replit) and coordinates them to complete complex software development workflows — from full app generation to bug fixing, refactoring, and code review.

The core design principle is **separation of concerns**: the orchestrator handles planning, routing, context management, and recovery, while each agent specializes in a narrow set of capabilities. Agents communicate through a well-defined contract and never interact with each other directly — all coordination flows through the orchestrator.

```
┌─────────────────────────────────────────────────────────────────────┐
│                         User / CLI / Frontend                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTP / SSE
┌──────────────────────────────▼──────────────────────────────────────┐
│                          Orchestrator (Flask)                        │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │  Router   │ │ Workflow │ │ Context  │ │ Policy   │ │ Recovery │ │
│  │          │ │  Engine  │ │  Engine  │ │  Engine  │ │ Manager  │ │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ │
│       │            │            │            │            │        │
│  ┌────▼────────────▼────────────▼────────────▼────────────▼─────┐  │
│  │                      Dispatcher                               │  │
│  │  (async, file-locking, fallback chains, SSE events)          │  │
│  └────┬──────────┬──────────┬──────────┬──────────────────────┘  │
│       │          │          │          │                           │
└───────┼──────────┼──────────┼──────────┼───────────────────────────┘
        │          │          │          │
   ┌────▼───┐ ┌───▼──┐  ┌────▼───┐  ┌───▼───┐
   │OpenHands│ │Aider │  │  Bolt  │  │Replit │
   │ :3001   │ │:3002 │  │ :3003  │  │:3004  │
   └─────────┘ └──────┘  └────────┘  └───────┘
        │          │          │          │
        └──────────┴──────────┴──────────┘
                   │
          ┌────────▼────────┐
          │  Redis Pub/Sub   │  (event bus / SSE streaming)
          └────────┬────────┘
                   │
     ┌─────────────▼──────────────┐
     │      Memory Subsystem       │
     │  ┌────────┐ ┌───────────┐  │
     │  │ Short- │ │  Long-    │  │
     │  │ Term   │ │  Term     │  │
     │  ├────────┤ ├───────────┤  │
     │  │Semantic│ │  Project  │  │
     │  │        │ │  History  │  │
     │  └────────┘ └───────────┘  │
     └────────────────────────────┘
```

---

## Components

### 1. Orchestrator

The orchestrator is the central nervous system. It is a Flask application (`orchestrator/app.py`) that exposes HTTP endpoints and Server-Sent Events (SSE) for real-time progress streaming.

#### Router (`orchestrator/router.py`)

Resolves agent names to URLs using environment variables. Convention: `AGENT_{NAME}_URL` (e.g., `AGENT_BOLT_URL`). Falls back to `OPENHANDS_URL/{agent_name}` if no specific URL is set.

#### Workflow Engine (`orchestrator/workflow_engine.py`)

Executes workflows by:
1. Resolving task dependencies via topological sort (`planning/dependency_resolver.py`)
2. Dispatching each task to the appropriate agent
3. Publishing events via Redis Pub/Sub
4. Running a completeness check after all tasks finish (`verification/completeness_checker.py`)

#### Dispatcher (`orchestrator/dispatcher.py`)

The production-grade coordinator. Key responsibilities:

- **Policy loading**: Reads routing and workflow policies from `policies/*.json`
- **Smart routing**: Routes tasks based on type + complexity analysis (keyword matching + word count)
- **File locking**: Ensures one agent owns a file at a time (`FileLock` class)
- **Fallback chains**: When an agent fails, falls back to a secondary agent (e.g., Bolt → Aider → OpenHands)
- **Concurrency control**: Per-agent semaphores enforce `max_concurrent` limits
- **Context trimming**: Trims context to per-agent token limits before dispatch
- **SSE events**: Broadcasts `workflow_started`, `step_progress`, `agent_started`, `agent_completed`, `agent_failed`, `workflow_completed`, `workflow_failed` events
- **State persistence**: Saves workflow state to `state/workflows.json` across restarts; interrupted workflows are marked as such on recovery

#### Policy Engine (`orchestrator/policy_engine.py`)

Loads and enforces execution policies: max parallel agents, max retry attempts, routing rules, and agent boundaries (which agent can create vs. edit files).

#### Context Engine (`orchestrator/context_engine.py`)

Compiles context for each agent by gathering relevant files, decisions, and memory items. Works with `memory/context_window_manager.py` for smart context allocation that never exceeds model token limits.

#### Recovery Manager (`orchestrator/recovery_manager.py`)

Handles agent failures by deciding whether to retry, fall back to another agent, or abort. Uses exponential backoff for retries.

#### Resource Engine (`orchestrator/resource_engine.py`)

Tracks resource usage (memory, CPU) per agent container and enforces limits defined in `system_contracts/resource_schema.md`.

#### Scheduler (`orchestrator/scheduler.py`)

Manages the priority task queue and schedules tasks for execution when agent capacity becomes available.

#### SSE Bus (`orchestrator/sse_bus.py`)

Publishes structured events to Redis Pub/Sub channels (`agent:planner:out`, `agent:verifier:out`, `orchestrator:events`). The Flask `/sse` endpoint subscribes to these channels and streams events to connected clients.

### 2. Agents

Each agent is an independent service running in its own container. All agents implement the `BaseAgent` abstract class (`agents/base_agent.py`), which defines the behavioral contract:

- **`execute(task, context) -> dict`**: Perform the task and return a standardized result
- **`health_check() -> bool`**: Probe the agent's `/health` endpoint
- **`get_status() -> dict`**: Return current status (idle/busy, task count, error count)

#### Agent Capabilities

| Agent     | Port | Capabilities                                           | Can Create | Can Edit | Max Concurrent |
|-----------|------|--------------------------------------------------------|------------|----------|---------------|
| OpenHands | 3001 | Autonomous execution, code review, debugging           | ✅         | ✅       | 1             |
| Aider     | 3002 | Precision editing, refactoring, bug fixing, patching  | ❌         | ✅       | 2             |
| Bolt      | 3003 | App scaffolding, UI generation, prototyping            | ✅         | ❌       | 1             |
| Replit    | 3004 | Testing, verification, code execution, preview         | ❌         | ❌       | 2             |

#### Fallback Chain

```
bolt   → aider   → openhands
aider  → openhands
replit → openhands
openhands → (none, terminal)
```

#### Adapters

Each agent has an adapter (`agents/{name}/adapter.py`) that:
1. Translates the orchestrator's task format into the agent's native API format
2. Makes the HTTP call with configurable timeout
3. Translates the agent's response back into the standard `AgentResponse` format
4. Handles connection errors, timeouts, and HTTP errors gracefully (returns `offline` status instead of crashing)

### 3. Memory Subsystem

The memory subsystem provides four complementary stores, all implementing the `MemoryStore` interface from `memory/core/__init__.py`:

| Store | Class | Purpose | Backend |
|-------|-------|---------|---------|
| Short-term | `WorkingMemory` | Active workflow context, TTL-based | In-process dict |
| Long-term | `PersistentMemory` | Durable decisions, patterns, preferences | JSON files on disk |
| Semantic | `SemanticMemory` | Meaning-level retrieval | TF-IDF (or ChromaDB) |
| Project History | `ProjectHistory` | Execution outcomes for learning | JSON files on disk |

#### Memory Flow

1. **Workflow start**: `load_context_for_workflow()` in `memory/vector_store.py` searches for similar past projects and loads user preferences
2. **During execution**: `WorkingMemory` holds the active context (files, decisions, errors); `ContextWindowManager` ensures the context fits within the target agent's token limit
3. **Step completion**: Results are recorded in `ProjectHistory` for analytics
4. **Workflow completion**: Learnings and patterns are extracted and stored in `PersistentMemory` and `SemanticMemory` for future retrieval

### 4. Planning & Verification

#### Dependency Resolver (`planning/dependency_resolver.py`)

Topological sort with cycle detection. Groups independent tasks into parallel execution levels using Kahn's algorithm.

#### Completeness Checker (`verification/completeness_checker.py`)

Validates that all tasks have required fields (`id`, `agent_id`, `action`) and that all dependency references are valid.

### 5. Shared Layer

The `shared/` package provides cross-cutting concerns used by all subsystems:

- **`shared.contracts`**: Dataclass definitions (`WorkflowContract`, `TaskContract`, `AgentContract`) — framework-agnostic data shapes
- **`shared.models`**: Pydantic models (`WorkflowRequest`, `TaskRequest`, `AgentResponse`, `ErrorResponse`) — runtime validation
- **`shared.schemas`**: JSON Schemas (draft-07) — for cross-language validation and API documentation
- **`shared.utils`**: Utility functions (`generate_id`, `timestamp_utc`, `safe_json_loads`, `merge_dicts`, `truncate_text`, etc.)

---

## Data Flow

### Full App Generation Workflow

```
User Request
    │
    ▼
POST /dispatch  ──▶  WorkflowEngine.run_workflow()
    │                        │
    │                        ▼
    │              resolve_dependencies()  ──▶  ordered task list
    │                        │
    │                        ▼
    │              ┌─── Step 1: OpenHands (analyze) ────┐
    │              │   • Context compiled & trimmed       │
    │              │   • POST /execute on agent:3001     │
    │              │   • Result: analysis summary        │
    │              └──────────────┬─────────────────────┘
    │                             ▼
    │              ┌─── Step 2: Bolt (scaffold) ──────────┐
    │              │   • Fallback: openhands              │
    │              │   • POST /execute on agent:3003       │
    │              │   • Result: modified_files list       │
    │              └──────────────┬─────────────────────┘
    │                             ▼
    │              ┌─── Step 3: Aider (edit) ─────────────┐
    │              │   • Fallback: openhands              │
    │              │   • POST /execute on agent:3002       │
    │              │   • Result: modified_files list       │
    │              └──────────────┬─────────────────────┘
    │                             ▼
    │              ┌─── Step 4: Replit (test) ────────────┐
    │              │   • POST /execute on agent:3004       │
    │              │   • Result: test pass/fail            │
    │              └──────────────┬─────────────────────┘
    │                             ▼
    │              ┌─── Step 5: OpenHands (review) ───────┐
    │              │   • POST /execute on agent:3001       │
    │              │   • Result: review report             │
    │              └──────────────┬─────────────────────┘
    │                             ▼
    │              check_completeness()
    │                             │
    ▼                             ▼
Response ◀── { results, complete: true/false }
    │
    ▼
SSE stream (throughout) ──▶ Frontend real-time updates
    │
    ▼
ProjectHistory.record_completion()
    │
    ├──▶ Learnings stored in PersistentMemory
    └──▶ Patterns indexed in SemanticMemory
```

### Event Flow (SSE)

All workflow events are published to Redis Pub/Sub and streamed to clients via the `/sse` endpoint:

1. `workflow_started` — workflow ID, type, phases, step count, complexity
2. `step_progress` — current step N/total, agent → action, percent complete
3. `agent_started` — agent, action, step, task_id
4. `agent_completed` / `agent_failed` — agent, action, status, duration, file count, summary
5. `workflow_completed` / `workflow_failed` — workflow ID, steps completed, total duration

---

## Design Decisions

### 1. Sequential Step Execution with Fallback

Workflows execute steps **sequentially** (not in parallel) because each step typically depends on the output of the previous one (e.g., you can't edit files before they're scaffolded). Parallelism is reserved for independent tasks within a single step, controlled by per-agent semaphores.

**Rationale**: Parallel execution of dependent steps would require complex merge logic and risk file conflicts. The sequential model is simpler, more predictable, and easier to debug.

### 2. Agent Specialization (No General-Purpose Agents)

Each agent has a narrow, non-overlapping capability set. Bolt can scaffold but not edit; Aider can edit but not create; Replit can test but not modify files. This prevents agents from stepping on each other's work and makes routing decisions deterministic.

**Rationale**: General-purpose agents lead to unpredictable behavior and make it impossible to enforce file-ownership rules. Specialization enables the `FileLock` mechanism and the fallback chain.

### 3. File-Based Persistence (Not a Database)

Workflow state, long-term memory, and project history are persisted as JSON files on disk, not in a database. This keeps the system deployable without a database dependency and makes state inspection trivial (`cat state/workflows.json`).

**Trade-off**: This limits scalability for high-throughput deployments. For production scale, `PersistentMemory` and `ProjectHistory` could be backed by Postgres without changing their public API.

### 4. Redis as Event Bus (Not as State Store)

Redis is used exclusively for Pub/Sub event streaming, not for persistent state. State lives in JSON files; Redis is ephemeral. This means a Redis crash does not lose workflow state — only the live event stream is interrupted.

### 5. Context Trimming Per Agent

Each agent has a different context limit (OpenHands: 60K chars, Aider: 30K, Bolt: 20K, Replit: 10K). The dispatcher trims context before sending it to each agent, dropping files that exceed the limit. This prevents token-overflow errors and ensures each agent gets a context size it can handle.

### 6. Recovery via Fallback Chains (Not Just Retries)

When an agent fails, the system first tries to retry (with exponential backoff), then falls back to a secondary agent. The fallback chain is defined in `policies/routing-policy.json` and can be overridden per-step in the workflow policy.

### 7. Shared Contracts as the Source of Truth

The `shared/contracts` dataclasses define the canonical data shapes. The Pydantic models (`shared/models`) and JSON Schemas (`shared/schemas`) are derived from the same concepts. This ensures the orchestrator, agents, and external clients all agree on the data format.

---

## Deployment

### Docker Compose

```yaml
services:
  orchestrator:
    build:
      dockerfile: Dockerfile.orchestrator
    ports:
      - "8000:8000"
    environment:
      - REDIS_URL=redis://redis:6379
      - OPENHANDS_URL=http://openhands:3001
      - AGENT_AIDER_URL=http://aider:3002
      - AGENT_BOLT_URL=http://bolt:3003
      - AGENT_REPLIT_URL=http://replit:3004
    depends_on:
      - redis

  openhands:
    build:
      dockerfile: agents/openhands/Dockerfile
    ports:
      - "3001:3001"

  aider:
    build:
      dockerfile: agents/aider/Dockerfile
    ports:
      - "3002:3002"

  bolt:
    build:
      dockerfile: agents/bolt/Dockerfile
    ports:
      - "3003:3003"

  replit:
    build:
      dockerfile: agents/replit/Dockerfile
    ports:
      - "3004:3004"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
```

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `REDIS_URL` | Yes | `redis://localhost:6379` | Redis connection string |
| `OPENHANDS_URL` | No | `http://localhost:3001` | OpenHands agent base URL |
| `AGENT_AIDER_URL` | No | — | Aider agent URL |
| `AGENT_BOLT_URL` | No | — | Bolt agent URL |
| `AGENT_REPLIT_URL` | No | — | Replit agent URL |
| `AGENT_TOKEN` | No | — | Bearer token for agent HTTP calls |
| `DATABASE_URL` | No | — | Postgres connection string (optional) |
| `ORCHESTRATOR_PORT` | No | `3001` | Orchestrator listen port |

---

## Execution Modes

| Mode | Behavior |
|------|----------|
| `safe` (default) | Continues on errors, allows retries, runs all validation |
| `fast` | Skips quality checks, minimal validation, fewer retries |
| `strict` | Stops on first error, maximum validation, no fallback |

---

## Workflow Types

All workflow definitions live in `policies/workflow-policy.json`. Each workflow has phases, steps (with agent/action/timeout/fallback), failure handling, and validation requirements.

| Workflow | Phases | Steps | Description |
|----------|--------|-------|-------------|
| `full-app-generation` | context → plan → execute → verify → learn | 5 | Analyze → Scaffold (Bolt) → Edit (Aider) → Test (Replit) → Review (OpenHands) |
| `refactoring` | context → plan → execute → verify → learn | 3 | Analyze → Refactor (Aider) → Test (Replit) |
| `bug-fixing` | context → plan → execute → verify → learn | 3 | Diagnose → Fix (Aider) → Verify (Replit) |
| `prototyping` | context → plan → execute → verify → learn | 2 | Generate (Bolt) → Preview (Replit) |
| `code-review` | context → plan → execute → verify → learn | 1 | Review (OpenHands) |
