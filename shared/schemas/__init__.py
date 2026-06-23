"""
Shared JSON Schemas — for API validation, documentation, and cross-language use.

These are plain-dict JSON Schemas (draft-07) that mirror the Pydantic models in
``shared.models``.  They are useful when you need to validate JSON outside of
Python (e.g. in a frontend, a gateway, or a database CHECK constraint) or when
you want to generate OpenAPI/Swagger documentation without importing Pydantic.
"""

from __future__ import annotations

from typing import Any, Dict

# ── Reusable fragments ─────────────────────────────────────────────────────────

_UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
_ISO8601_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})?$"

_AGENT_ENUM = ["openhands", "aider", "bolt", "replit"]
_WORKFLOW_TYPE_ENUM = [
    "full-app-generation",
    "refactoring",
    "bug-fixing",
    "prototyping",
    "code-review",
]
_STATUS_ENUM = ["success", "error", "timeout", "offline", "skipped"]
_MODE_ENUM = ["safe", "fast", "strict"]


# ── Workflow Schema ────────────────────────────────────────────────────────────

workflow_schema: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "WorkflowRequest",
    "description": "Request body for dispatching a workflow to the orchestrator.",
    "type": "object",
    "required": ["type"],
    "properties": {
        "type": {
            "type": "string",
            "enum": _WORKFLOW_TYPE_ENUM,
            "description": "Workflow type to execute.",
        },
        "requirements": {
            "type": "string",
            "description": "Natural-language description of the goal.",
            "minLength": 0,
            "maxLength": 10000,
        },
        "stack": {
            "type": "string",
            "description": "Target technology stack.",
            "maxLength": 500,
        },
        "mode": {
            "type": "string",
            "enum": _MODE_ENUM,
            "default": "safe",
            "description": "Execution mode.",
        },
        "payload": {
            "type": "object",
            "description": "Free-form payload for the workflow.",
            "additionalProperties": True,
        },
        "files": {
            "type": "object",
            "description": "Map of file-path to file-content to seed the workflow.",
            "additionalProperties": {"type": "string"},
        },
    },
    "additionalProperties": False,
    "examples": [
        {
            "type": "full-app-generation",
            "requirements": "Build a REST API with FastAPI that manages a todo list",
            "stack": "python fastapi",
            "mode": "safe",
        }
    ],
}


# ── Task Schema ───────────────────────────────────────────────────────────────

task_schema: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "TaskRequest",
    "description": "Request body for dispatching a single task to an agent.",
    "type": "object",
    "required": ["action", "agent"],
    "properties": {
        "id": {
            "type": "string",
            "pattern": _UUID_PATTERN,
            "description": "Unique task identifier (UUID). Auto-generated if omitted.",
        },
        "workflow_id": {
            "type": "string",
            "description": "Parent workflow ID.",
        },
        "action": {
            "type": "string",
            "description": "Action to perform (e.g. scaffold, edit, test, review).",
            "minLength": 1,
            "maxLength": 200,
        },
        "agent": {
            "type": "string",
            "enum": _AGENT_ENUM,
            "description": "Target agent.",
        },
        "payload": {
            "type": "object",
            "description": "Action-specific payload.",
            "additionalProperties": True,
        },
        "context": {
            "type": "object",
            "description": "Compiled context (files, decisions, etc.).",
            "additionalProperties": True,
        },
        "dependencies": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Task IDs that must complete first.",
        },
        "timeout": {
            "type": "integer",
            "minimum": 1,
            "maximum": 3600,
            "default": 300,
            "description": "Timeout in seconds.",
        },
        "max_retries": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10,
            "default": 2,
            "description": "Maximum retry attempts.",
        },
        "fallback": {
            "type": ["string", "null"],
            "enum": _AGENT_ENUM + [None],
            "description": "Fallback agent if the primary agent fails.",
        },
    },
    "additionalProperties": False,
}


# ── Agent Response Schema ─────────────────────────────────────────────────────

agent_response_schema: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "AgentResponse",
    "description": "Standard response returned by every agent adapter.",
    "type": "object",
    "required": ["task_id", "agent_id", "status"],
    "properties": {
        "task_id": {
            "type": "string",
            "description": "The task ID that was executed.",
        },
        "agent_id": {
            "type": "string",
            "enum": _AGENT_ENUM,
            "description": "The agent that handled the task.",
        },
        "status": {
            "type": "string",
            "enum": _STATUS_ENUM,
            "description": "Outcome of the task.",
        },
        "duration_s": {
            "type": "number",
            "minimum": 0,
            "description": "Wall-clock duration in seconds.",
        },
        "modified_files": {
            "type": "array",
            "items": {"type": "string"},
            "description": "File paths created or modified.",
        },
        "summary": {
            "type": "string",
            "description": "Human-readable summary.",
        },
        "next_actions": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Suggested follow-up actions.",
        },
        "artifacts": {
            "type": "array",
            "items": {"type": "object"},
            "description": "Structured artifacts.",
        },
        "error": {
            "type": ["string", "null"],
            "description": "Error message if status is not 'success'.",
        },
    },
    "additionalProperties": False,
}


# ── Error Response Schema ─────────────────────────────────────────────────────

error_response_schema: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "ErrorResponse",
    "description": "Standard error envelope returned by all endpoints.",
    "type": "object",
    "required": ["error"],
    "properties": {
        "error": {
            "type": "string",
            "description": "Human-readable error message.",
        },
        "error_code": {
            "type": "string",
            "default": "INTERNAL_ERROR",
            "description": "Machine-readable error code.",
        },
        "details": {
            "type": ["object", "null"],
            "description": "Additional structured details.",
            "additionalProperties": True,
        },
        "request_id": {
            "type": ["string", "null"],
            "description": "Correlation ID for tracing.",
        },
        "timestamp": {
            "type": "string",
            "pattern": _ISO8601_PATTERN,
            "description": "ISO-8601 UTC timestamp.",
        },
    },
    "additionalProperties": False,
}


# ── Workflow Response Schema ──────────────────────────────────────────────────

workflow_response_schema: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "WorkflowResponse",
    "description": "Response for workflow dispatch endpoints.",
    "type": "object",
    "required": ["success", "workflow_id", "workflow_type"],
    "properties": {
        "success": {"type": "boolean"},
        "workflow_id": {"type": "string"},
        "workflow_type": {"type": "string"},
        "steps_completed": {"type": "integer", "minimum": 0},
        "results": {
            "type": "array",
            "items": {"type": "object"},
        },
        "error": {"type": ["string", "null"]},
    },
    "additionalProperties": False,
}


# ── Validation helper ──────────────────────────────────────────────────────────

def validate(instance: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    """Lightweight schema validator.

    Uses ``jsonschema`` if available, otherwise falls back to a basic
    type/required-field check so the module is usable without the
    ``jsonschema`` dependency installed.
    """
    try:
        import jsonschema  # type: ignore
        jsonschema.validate(instance=instance, schema=schema)
        return {"valid": True, "errors": []}
    except ImportError:
        # Fallback: check required fields and top-level types
        errors = []
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"Missing required field: '{req}'")
        props = schema.get("properties", {})
        for key, value in instance.items():
            if key in props:
                expected = props[key].get("type")
                if expected == "string" and not isinstance(value, str):
                    errors.append(f"Field '{key}' must be a string")
                elif expected == "integer" and not isinstance(value, int):
                    errors.append(f"Field '{key}' must be an integer")
                elif expected == "boolean" and not isinstance(value, bool):
                    errors.append(f"Field '{key}' must be a boolean")
                elif expected == "array" and not isinstance(value, list):
                    errors.append(f"Field '{key}' must be an array")
                elif expected == "object" and not isinstance(value, dict):
                    errors.append(f"Field '{key}' must be an object")
        return {"valid": len(errors) == 0, "errors": errors}


__all__ = [
    "workflow_schema",
    "task_schema",
    "agent_response_schema",
    "error_response_schema",
    "workflow_response_schema",
    "validate",
]
