"""
Shared Pydantic Models — request/response validation for the orchestrator API.

These models are the *runtime validation* layer.  They use Pydantic v2 and are
used by the Flask orchestrator (and any future FastAPI migration) to validate
incoming JSON and serialise outgoing responses.

The plain-dataclass equivalents (for framework-agnostic use) live in
``shared.contracts``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


# ── Helpers ────────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid4())


# ── Request Models ─────────────────────────────────────────────────────────────

class WorkflowRequest(BaseModel):
    """Request body for ``POST /dispatch`` (and ``POST /workflows/{type}``).

    A workflow request contains the user's high-level goal plus optional
    metadata that influences routing and execution.
    """
    type: str = Field(
        ...,
        description="Workflow type. One of: full-app-generation, refactoring, "
                    "bug-fixing, prototyping, code-review.",
        examples=["full-app-generation"],
    )
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Free-form payload. Typically contains 'requirements', "
                    "'stack', 'files', and 'mode' keys.",
    )
    requirements: str = Field(
        default="",
        description="Natural-language description of what the user wants built or fixed.",
    )
    stack: str = Field(
        default="",
        description="Target technology stack, e.g. 'python fastapi' or 'react typescript'.",
    )
    mode: str = Field(
        default="safe",
        description="Execution mode: 'safe' (default), 'fast', or 'strict'.",
    )
    files: Dict[str, str] = Field(
        default_factory=dict,
        description="Optional map of file-path → file-content to seed the workflow.",
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {
            "full-app-generation",
            "refactoring",
            "bug-fixing",
            "prototyping",
            "code-review",
        }
        if v not in allowed:
            raise ValueError(
                f"Invalid workflow type '{v}'. Must be one of: {', '.join(sorted(allowed))}"
            )
        return v

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        allowed = {"safe", "fast", "strict"}
        if v not in allowed:
            raise ValueError(
                f"Invalid mode '{v}'. Must be one of: {', '.join(sorted(allowed))}"
            )
        return v


class TaskRequest(BaseModel):
    """Request body for dispatching a single task to a specific agent.

    Used internally by the dispatcher and exposed via ``POST /tasks/dispatch``.
    """
    id: str = Field(default_factory=_uuid, description="Unique task identifier (UUID).")
    workflow_id: str = Field(default="", description="Parent workflow ID, if part of a workflow.")
    action: str = Field(..., description="Action to perform, e.g. 'scaffold', 'edit', 'test'.")
    agent: str = Field(
        ...,
        description="Target agent: openhands, aider, bolt, or replit.",
    )
    payload: Dict[str, Any] = Field(
        default_factory=dict,
        description="Action-specific payload.",
    )
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Compiled context for the agent (files, decisions, etc.).",
    )
    dependencies: List[str] = Field(
        default_factory=list,
        description="Task IDs that must complete before this task can start.",
    )
    timeout: int = Field(default=300, ge=1, le=3600, description="Timeout in seconds.")
    max_retries: int = Field(default=2, ge=0, le=10, description="Maximum retry attempts.")
    fallback: Optional[str] = Field(default=None, description="Fallback agent if this agent fails.")

    @field_validator("agent")
    @classmethod
    def validate_agent(cls, v: str) -> str:
        allowed = {"openhands", "aider", "bolt", "replit"}
        if v not in allowed:
            raise ValueError(
                f"Invalid agent '{v}'. Must be one of: {', '.join(sorted(allowed))}"
            )
        return v


# ── Response Models ────────────────────────────────────────────────────────────

class AgentResponse(BaseModel):
    """Standard response returned by every agent adapter after execution.

    This is the *output* side of the agent contract — every adapter's
    ``execute()`` method must return a dict that can be validated against
    this model.
    """
    task_id: str = Field(..., description="The task ID that was executed.")
    agent_id: str = Field(..., description="The agent that handled the task.")
    status: str = Field(
        ...,
        description="Outcome: success, error, timeout, offline, or skipped.",
    )
    duration_s: float = Field(default=0.0, description="Wall-clock duration in seconds.")
    modified_files: List[str] = Field(
        default_factory=list,
        description="List of file paths created or modified.",
    )
    summary: str = Field(default="", description="Human-readable summary of what happened.")
    next_actions: List[str] = Field(
        default_factory=list,
        description="Suggested follow-up actions.",
    )
    artifacts: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Structured artifacts (e.g. test results, review comments).",
    )
    error: Optional[str] = Field(default=None, description="Error message if status is not success.")

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        allowed = {"success", "error", "timeout", "offline", "skipped"}
        if v not in allowed:
            raise ValueError(
                f"Invalid status '{v}'. Must be one of: {', '.join(sorted(allowed))}"
            )
        return v


class WorkflowResponse(BaseModel):
    """Response for workflow dispatch endpoints."""
    success: bool
    workflow_id: str
    workflow_type: str
    steps_completed: int = 0
    results: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None


class ErrorResponse(BaseModel):
    """Standard error envelope returned by all endpoints on failure."""
    error: str = Field(..., description="Human-readable error message.")
    error_code: str = Field(
        default="INTERNAL_ERROR",
        description="Machine-readable error code for programmatic handling.",
    )
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional structured details about the error.",
    )
    request_id: Optional[str] = Field(
        default=None,
        description="Request/correlation ID for tracing.",
    )
    timestamp: str = Field(default_factory=_utcnow, description="ISO-8601 UTC timestamp.")


class HealthResponse(BaseModel):
    """Response for health-check endpoints."""
    status: str = Field(default="ok", description="'ok' or 'degraded'.")
    version: str = Field(default="1.0.0", description="Service version.")
    agents: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Per-agent health status.",
    )


__all__ = [
    "WorkflowRequest",
    "TaskRequest",
    "AgentResponse",
    "WorkflowResponse",
    "ErrorResponse",
    "HealthResponse",
]
