# AI Engineering OS

A hybrid multi-agent system for AI-driven software engineering. This system orchestrates multiple AI agents to collaborate on complex software development tasks.

## Architecture

User Request → Meta-Agent Layer → Existing Agent Containers

## Meta-Agent Layer

The Meta-Agent is an intelligent control layer above the existing multi-container agent system. It provides:

### Components

| Module | Purpose |
|--------|---------|
| intent_engine | Analyzes and classifies user goals into task types |
| planning_engine | Generates ordered execution plans with subtasks |
| agent_selector | Selects the best agent for each subtask |
| coordination_manager | Manages task/file ownership to prevent conflicts |
| execution_guard | Protects against runaway execution |
| quality_manager | Validates agent outputs |
| memory_manager | Tracks workflow state and decisions |
| result_assembler | Merges sub-results into unified response |

### How Task Routing Works

1. Intent Analysis: User goal is classified (e.g., full_app_build, bug_fix, refactor)
2. Planning: Goal is converted into ordered subtasks with dependencies
3. Coordination: File/task ownership is tracked to prevent conflicts
4. Agent Selection: Each subtask is assigned to the best-suited agent
5. Execution Guard: Monitors for loops, timeouts, and repeated failures
6. Quality Check: Agent outputs are validated before acceptance
7. Memory: Workflow state is persisted for future reference
8. Assembly: Results are merged into a final unified response

### Conflict Prevention

- A task may only have one active owner at a time
- A file may only have one editing owner unless marked merge-safe
- Parallel execution only for independent tasks
- Automatic fallback to secondary agents on failure

## API Endpoints

### POST /meta/execute

Execute a goal through the Meta-Agent intelligent control layer.

Request:
{
  "goal": "Build a REST API with FastAPI",
  "stack": "python fastapi",
  "mode": "safe"
}

### GET /meta/workflow/{workflow_id}

Get the state of a specific workflow.

### GET /meta/workflows

List all workflow executions.

### Execution Modes

- safe: Default. Continues on errors, allows retries
- fast: Skip quality checks, minimal validation
- strict: Stop on first error, maximum validation

## Multi-Agent Containers

| Container | Port | Purpose |
|----------|------|---------|
| orchestrator | 8000 | FastAPI server + Meta-Agent |
| openhands | 3001 | Autonomous execution agent |
| aider | 3002 | Precision editing agent |
| bolt | 3003 | Frontend/UI generation |
| replit | 3004 | Testing and sandbox |

## Quick Start

docker compose up --build

pip install -r requirements.txt
python orchestrator/main.py

## License

MIT
