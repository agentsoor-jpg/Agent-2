# Workflow Examples — AI Engineering OS

This document provides real-world workflow examples with complete `curl` commands and expected responses. All examples assume the orchestrator is running at `http://localhost:8000`.

---

## 1. Full App Generation

Generate a complete application from a natural-language description. This is the most complex workflow, running 5 steps: Analyze → Scaffold → Edit → Test → Review.

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "full-app-generation",
    "requirements": "Build a REST API with FastAPI that manages a todo list. It should have endpoints for creating, reading, updating, and deleting todos. Use SQLAlchemy for the database and Pydantic for validation.",
    "stack": "python fastapi sqlalchemy",
    "mode": "safe"
  }'
```

### Expected Response (200 OK)

```json
{
  "success": true,
  "workflow_id": "550e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "full-app-generation",
  "steps_completed": 5,
  "results": [
    {
      "task_id": "660e8400-e29b-41d4-a716-446655440001",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 12.5,
      "modified_files": [],
      "summary": "Analyzed requirements. Recommended project structure: main.py (FastAPI app), models.py (SQLAlchemy models), schemas.py (Pydantic schemas), database.py (DB connection), crud.py (CRUD operations).",
      "next_actions": ["scaffold"],
      "artifacts": [
        {
          "type": "analysis",
          "recommended_structure": ["main.py", "models.py", "schemas.py", "database.py", "crud.py"],
          "stack": "fastapi + sqlalchemy + pydantic"
        }
      ]
    },
    {
      "task_id": "660e8400-e29b-41d4-a716-446655440002",
      "agent_id": "bolt",
      "status": "success",
      "duration_s": 45.2,
      "modified_files": ["main.py", "models.py", "schemas.py", "database.py", "crud.py", "requirements.txt"],
      "summary": "Scaffolded FastAPI project with 6 files. Basic structure created with placeholder implementations.",
      "next_actions": ["edit"],
      "artifacts": []
    },
    {
      "task_id": "660e8400-e29b-41d4-a716-446655440003",
      "agent_id": "aider",
      "status": "success",
      "duration_s": 28.7,
      "modified_files": ["main.py", "models.py", "schemas.py", "crud.py"],
      "summary": "Implemented all CRUD endpoints for Todo model. Added input validation with Pydantic schemas and proper error handling.",
      "next_actions": ["test"],
      "artifacts": []
    },
    {
      "task_id": "660e8400-e29b-41d4-a716-446655440004",
      "agent_id": "replit",
      "status": "success",
      "duration_s": 15.3,
      "modified_files": [],
      "summary": "Ran 8 tests. All passed. API endpoints verified: GET /todos, POST /todos, GET /todos/{id}, PUT /todos/{id}, DELETE /todos/{id}.",
      "next_actions": ["review"],
      "artifacts": [
        {
          "type": "test_results",
          "passed": 8,
          "failed": 0,
          "skipped": 0,
          "duration_s": 15.3
        }
      ]
    },
    {
      "task_id": "660e8400-e29b-41d4-a716-446655440005",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 22.1,
      "modified_files": [],
      "summary": "Code review complete. Project structure is clean. No critical issues. Minor suggestion: add pagination to GET /todos endpoint.",
      "next_actions": [],
      "artifacts": [
        {
          "type": "review",
          "score": 8.5,
          "issues": [
            {
              "severity": "low",
              "file": "main.py",
              "line": 25,
              "message": "Consider adding pagination to GET /todos for large datasets"
            }
          ]
        }
      ]
    }
  ]
}
```

### SSE Events (streamed during execution)

Connect to the SSE stream in a separate terminal to watch progress in real time:

```bash
curl -N http://localhost:8000/sse
```

```
data: {"event_type": "workflow_started", "workflow_id": "550e8400-...", "type": "full-app-generation", "phases": ["context", "plan", "execute", "verify", "learn"], "steps": 5, "complexity": "medium"}

data: {"event_type": "step_progress", "message": "Phase 1/5: openhands → analyze", "step": 0, "total": 5, "percent": 0}

data: {"event_type": "agent_started", "agent": "openhands", "action": "analyze", "step": 0, "task_id": "660e8400-..."}

data: {"event_type": "agent_completed", "agent": "openhands", "action": "analyze", "step": 0, "status": "success", "duration_s": 12.5, "files": 0, "summary": "Analyzed requirements..."}

data: {"event_type": "step_progress", "message": "Phase 2/5: bolt → scaffold", "step": 1, "total": 5, "percent": 20}

data: {"event_type": "agent_started", "agent": "bolt", "action": "scaffold", "step": 1, "task_id": "660e8400-..."}

data: {"event_type": "agent_completed", "agent": "bolt", "action": "scaffold", "step": 1, "status": "success", "duration_s": 45.2, "files": 6, "summary": "Scaffolded FastAPI project..."}

data: {"event_type": "step_progress", "message": "Phase 3/5: aider → edit", "step": 2, "total": 5, "percent": 40}

data: {"event_type": "agent_started", "agent": "aider", "action": "edit", "step": 2, "task_id": "660e8400-..."}

data: {"event_type": "agent_completed", "agent": "aider", "action": "edit", "step": 2, "status": "success", "duration_s": 28.7, "files": 4, "summary": "Implemented all CRUD endpoints..."}

data: {"event_type": "step_progress", "message": "Phase 4/5: replit → test", "step": 3, "total": 5, "percent": 60}

data: {"event_type": "agent_started", "agent": "replit", "action": "test", "step": 3, "task_id": "660e8400-..."}

data: {"event_type": "agent_completed", "agent": "replit", "action": "test", "step": 3, "status": "success", "duration_s": 15.3, "files": 0, "summary": "Ran 8 tests. All passed."}

data: {"event_type": "step_progress", "message": "Phase 5/5: openhands → review", "step": 4, "total": 5, "percent": 80}

data: {"event_type": "agent_started", "agent": "openhands", "action": "review", "step": 4, "task_id": "660e8400-..."}

data: {"event_type": "agent_completed", "agent": "openhands", "action": "review", "step": 4, "status": "success", "duration_s": 22.1, "files": 0, "summary": "Code review complete..."}

data: {"event_type": "workflow_completed", "workflow_id": "550e8400-...", "steps_completed": 5, "duration_s": 123.8}
```

---

## 2. Bug Fixing

Fix a specific bug in an existing codebase. This workflow runs 3 steps: Diagnose → Fix → Verify.

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "bug-fixing",
    "requirements": "The todo API returns 500 Internal Server Error when creating a todo with an empty title. The error should be a 422 Validation Error instead. Fix the input validation in the POST /todos endpoint.",
    "stack": "python fastapi",
    "mode": "safe",
    "files": {
      "main.py": "from fastapi import FastAPI\napp = FastAPI()\n\n@app.post(\"/todos\")\ndef create_todo(todo: dict):\n    # TODO: add validation\n    return todo"
    }
  }'
```

### Expected Response (200 OK)

```json
{
  "success": true,
  "workflow_id": "770e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "bug-fixing",
  "steps_completed": 3,
  "results": [
    {
      "task_id": "880e8400-e29b-41d4-a716-446655440001",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 8.3,
      "modified_files": [],
      "summary": "Diagnosed: The POST /todos endpoint accepts a raw dict instead of a Pydantic model, so FastAPI does not perform input validation. Empty title causes a downstream NoneType error in the database layer, resulting in 500. Fix: replace dict parameter with a Pydantic TodoCreate model with a required title field.",
      "next_actions": ["fix"],
      "artifacts": [
        {
          "type": "diagnosis",
          "root_cause": "Missing Pydantic schema for input validation",
          "affected_file": "main.py",
          "affected_line": 5
        }
      ]
    },
    {
      "task_id": "880e8400-e29b-41d4-a716-446655440002",
      "agent_id": "aider",
      "status": "success",
      "duration_s": 18.4,
      "modified_files": ["main.py", "schemas.py"],
      "summary": "Created TodoCreate Pydantic schema with required title field (min_length=1). Updated POST /todos endpoint to use the schema. FastAPI now returns 422 for empty titles.",
      "next_actions": ["verify"],
      "artifacts": []
    },
    {
      "task_id": "880e8400-e29b-41d4-a716-446655440003",
      "agent_id": "replit",
      "status": "success",
      "duration_s": 9.7,
      "modified_files": [],
      "summary": "Verified: POST /todos with empty title now returns 422 Validation Error (not 500). POST /todos with valid title returns 201 Created. All existing tests still pass.",
      "next_actions": [],
      "artifacts": [
        {
          "type": "verification",
          "tests_run": 5,
          "tests_passed": 5,
          "bug_resolved": true
        }
      ]
    }
  ]
}
```

---

## 3. Refactoring

Refactor an existing codebase to improve structure or maintainability. This workflow runs 3 steps: Analyze → Refactor → Test.

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "refactoring",
    "requirements": "Refactor the monolithic main.py (500 lines) into separate modules: routes, models, schemas, and database. The current file has all logic in one file which makes it hard to maintain.",
    "stack": "python fastapi",
    "mode": "safe",
    "files": {
      "main.py": "# 500 lines of mixed routes, models, schemas, and DB config..."
    }
  }'
```

### Expected Response (200 OK)

```json
{
  "success": true,
  "workflow_id": "990e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "refactoring",
  "steps_completed": 3,
  "results": [
    {
      "task_id": "aa0e8400-e29b-41d4-a716-446655440001",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 15.2,
      "modified_files": [],
      "summary": "Analyzed main.py (500 lines). Identified 4 logical groups: 1) Database config (lines 1-30), 2) SQLAlchemy models (lines 31-120), 3) Pydantic schemas (lines 121-200), 4) Route handlers (lines 201-500). Recommended split into database.py, models.py, schemas.py, and routes.py.",
      "next_actions": ["refactor"],
      "artifacts": [
        {
          "type": "analysis",
          "file": "main.py",
          "lines": 500,
          "proposed_modules": ["database.py", "models.py", "schemas.py", "routes.py"]
        }
      ]
    },
    {
      "task_id": "aa0e8400-e29b-41d4-a716-446655440002",
      "agent_id": "aider",
      "status": "success",
      "duration_s": 35.6,
      "modified_files": ["main.py", "database.py", "models.py", "schemas.py", "routes.py"],
      "summary": "Split main.py into 4 modules. main.py now imports and re-exports from the new modules for backward compatibility. All imports updated.",
      "next_actions": ["test"],
      "artifacts": []
    },
    {
      "task_id": "aa0e8400-e29b-41d4-a716-446655440003",
      "agent_id": "replit",
      "status": "success",
      "duration_s": 12.1,
      "modified_files": [],
      "summary": "All 12 existing tests pass after refactoring. No regressions detected. Import structure verified.",
      "next_actions": [],
      "artifacts": [
        {
          "type": "test_results",
          "passed": 12,
          "failed": 0,
          "regressions": 0
        }
      ]
    }
  ]
}
```

---

## 4. Prototyping

Quickly generate a prototype for evaluation. This workflow runs 2 steps: Generate → Preview. It uses the `fast` mode to skip quality checks.

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "prototyping",
    "requirements": "Create a React component that displays a kanban board with 3 columns: To Do, In Progress, and Done. Each column should show task cards with drag-and-drop support.",
    "stack": "react typescript",
    "mode": "fast"
  }'
```

### Expected Response (200 OK)

```json
{
  "success": true,
  "workflow_id": "bb0e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "prototyping",
  "steps_completed": 2,
  "results": [
    {
      "task_id": "cc0e8400-e29b-41d4-a716-446655440001",
      "agent_id": "bolt",
      "status": "success",
      "duration_s": 22.3,
      "modified_files": ["KanbanBoard.tsx", "TaskCard.tsx", "Column.tsx", "App.tsx", "index.css"],
      "summary": "Generated React kanban board with 3 columns and drag-and-drop using HTML5 Drag API. TypeScript types included.",
      "next_actions": ["preview"],
      "artifacts": []
    },
    {
      "task_id": "cc0e8400-e29b-41d4-a716-446655440002",
      "agent_id": "replit",
      "status": "success",
      "duration_s": 8.5,
      "modified_files": [],
      "summary": "Preview running at http://localhost:5173. Component renders correctly with 3 columns. Drag-and-drop functional.",
      "next_actions": [],
      "artifacts": [
        {
          "type": "preview",
          "url": "http://localhost:5173",
          "status": "running"
        }
      ]
    }
  ]
}
```

---

## 5. Code Review

Run a deep code review on an existing codebase. This workflow runs 1 step: Review. It uses `strict` mode for maximum validation.

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "code-review",
    "requirements": "Review the authentication module for security vulnerabilities. Check for: SQL injection, password hashing, JWT handling, and rate limiting.",
    "stack": "python",
    "mode": "strict",
    "files": {
      "auth.py": "import jwt\nimport sqlite3\n\ndef login(username, password):\n    conn = sqlite3.connect('db.sqlite')\n    c = conn.cursor()\n    c.execute(f\"SELECT * FROM users WHERE username='{username}' AND password='{password}'\")\n    user = c.fetchone()\n    if user:\n        token = jwt.encode({'user_id': user[0]}, 'secret', algorithm='HS256')\n        return token\n    return None"
    }
  }'
```

### Expected Response (200 OK)

```json
{
  "success": true,
  "workflow_id": "dd0e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "code-review",
  "steps_completed": 1,
  "results": [
    {
      "task_id": "ee0e8400-e29b-41d4-a716-446655440001",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 35.8,
      "modified_files": [],
      "summary": "Found 4 critical security vulnerabilities: SQL injection in login query, plaintext password storage, hardcoded JWT secret, no rate limiting on login endpoint.",
      "next_actions": [],
      "artifacts": [
        {
          "type": "review",
          "score": 2.0,
          "issues": [
            {
              "severity": "critical",
              "file": "auth.py",
              "line": 7,
              "title": "SQL Injection",
              "message": "Username and password are interpolated directly into the SQL query. Use parameterized queries instead: c.execute(\"SELECT * FROM users WHERE username=? AND password=?\", (username, password))"
            },
            {
              "severity": "critical",
              "file": "auth.py",
              "line": 7,
              "title": "Plaintext Password Storage",
              "message": "Passwords are compared in plaintext. Use bcrypt or argon2 for password hashing."
            },
            {
              "severity": "critical",
              "file": "auth.py",
              "line": 9,
              "title": "Hardcoded JWT Secret",
              "message": "JWT secret is hardcoded as 'secret'. Use an environment variable: os.getenv('JWT_SECRET')"
            },
            {
              "severity": "high",
              "file": "auth.py",
              "line": 4,
              "title": "No Rate Limiting",
              "message": "Login endpoint has no rate limiting. Add rate limiting to prevent brute-force attacks."
            }
          ]
        }
      ]
    }
  ]
}
```

---

## 6. Checking Workflow Status

After dispatching a workflow, you can poll its status:

### Request

```bash
curl http://localhost:8000/workflows/550e8400-e29b-41d4-a716-446655440000
```

### Expected Response (200 OK)

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "type": "full-app-generation",
  "status": "completed",
  "payload": {
    "requirements": "Build a REST API with FastAPI...",
    "stack": "python fastapi sqlalchemy",
    "mode": "safe"
  },
  "steps": 5,
  "results": ["..."],
  "complexity": "medium",
  "created_at": 1705320000.0,
  "updated_at": 1705320123.8
}
```

---

## 7. Listing All Workflows

### Request

```bash
curl http://localhost:8000/workflows
```

### Expected Response (200 OK)

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "type": "full-app-generation",
    "status": "completed",
    "complexity": "medium",
    "created_at": 1705320000.0,
    "updated_at": 1705320123.8
  },
  {
    "id": "770e8400-e29b-41d4-a716-446655440000",
    "type": "bug-fixing",
    "status": "completed",
    "complexity": "low",
    "created_at": 1705321000.0,
    "updated_at": 1705321050.3
  }
]
```

---

## 8. Checking Agent Health

### Request

```bash
curl http://localhost:8000/agents/status
```

### Expected Response (200 OK)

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
  "aider": {
    "agent_id": "aider",
    "endpoint": "http://aider:3002",
    "capabilities": ["EDIT", "REFACTOR", "FIX", "PATCH"],
    "status": "idle",
    "healthy": true,
    "task_count": 22,
    "error_count": 0,
    "current_task": null,
    "last_health_check": 1705320000.0
  },
  "bolt": {
    "agent_id": "bolt",
    "endpoint": "http://bolt:3003",
    "capabilities": ["SCAFFOLD", "GENERATE", "PROTOTYPE"],
    "status": "idle",
    "healthy": true,
    "task_count": 8,
    "error_count": 1,
    "current_task": null,
    "last_health_check": 1705320000.0
  },
  "replit": {
    "agent_id": "replit",
    "endpoint": "http://replit:3004",
    "capabilities": ["TEST", "VERIFY", "RUN", "PREVIEW"],
    "status": "idle",
    "healthy": true,
    "task_count": 12,
    "error_count": 0,
    "current_task": null,
    "last_health_check": 1705320000.0
  }
}
```

---

## 9. Handling Failures

When a workflow fails, the response includes the error and the step at which it failed:

### Request

```bash
curl -X POST http://localhost:8000/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "type": "full-app-generation",
    "requirements": "Build a complex microservices architecture with 10 services, event sourcing, and CQRS",
    "stack": "go kubernetes",
    "mode": "strict"
  }'
```

### Expected Response (200 OK — workflow failed at step 2)

```json
{
  "success": false,
  "workflow_id": "ff0e8400-e29b-41d4-a716-446655440000",
  "workflow_type": "full-app-generation",
  "steps_completed": 2,
  "results": [
    {
      "task_id": "11e8400-...",
      "agent_id": "openhands",
      "status": "success",
      "duration_s": 18.2,
      "summary": "Analyzed requirements. This is a very complex project requiring 10+ services."
    },
    {
      "task_id": "22e8400-...",
      "agent_id": "bolt",
      "status": "timeout",
      "duration_s": 300.0,
      "summary": "Bolt timed out after 300s. Fallback to openhands also failed: scope too large for single scaffold step.",
      "error": "Step 'scaffold' exceeded 300s timeout",
      "modified_files": [],
      "artifacts": []
    }
  ],
  "error": "Step 'scaffold' exceeded 300s timeout"
}
```

### SSE Events for the Failure

```
data: {"event_type": "workflow_started", "workflow_id": "ff0e8400-...", "type": "full-app-generation", "steps": 5, "complexity": "high"}

data: {"event_type": "agent_started", "agent": "bolt", "action": "scaffold", "step": 1, "task_id": "22e8400-..."}

data: {"event_type": "agent_failed", "agent": "bolt", "action": "scaffold", "step": 1, "status": "timeout", "duration_s": 300.0, "summary": "Bolt timed out after 300s"}

data: {"event_type": "step_progress", "message": "Falling back from bolt to openhands", "step": 1}

data: {"event_type": "agent_started", "agent": "openhands", "action": "scaffold", "step": 1, "task_id": "33e8400-..."}

data: {"event_type": "agent_failed", "agent": "openhands", "action": "scaffold", "step": 1, "status": "error", "duration_s": 120.0, "summary": "Scope too large for single scaffold step"}

data: {"event_type": "workflow_failed", "workflow_id": "ff0e8400-...", "error": "Step 'scaffold' exceeded 300s timeout", "step": 1}
```
