"""
Shared Contracts — canonical dataclass definitions for the AI Engineering OS.

These dataclasses describe the *shape* of data that flows between the
orchestrator, agents, and memory subsystems.  They are intentionally
framework-agnostic (plain ``dataclasses.dataclass``) so they can be imported
anywhere without pulling in Pydantic, Flask, or other runtime dependencies.

The Pydantic equivalents used for HTTP request/response validation live in
``shared.models`` and the JSON-Schema representations live in
``shared.schemas``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


# ── Enums ────────────────────────────────────────────────────────────────────

class WorkflowType(str, Enum):
    """Canonical workflow types supported by the orchestrator."""
    FULL_APP_GENERATION = "full-app-generation"
    REFACTORING = "refactoring"
    BUG_FIXING = "bug-fixing"
    PROTOTYPING = "prototyping"
    CODE_REVIEW = "code-review"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class TaskType(str, Enum):
    """Task types used for routing decisions (see policies/routing-policy.json)."""
    APP_SCAFFOLDING = "app_scaffolding"
    UI_GENERATION = "ui_generation"
    PROTOTYPING = "prototyping"
    FILE_EDITING = "file_editing"
    REFACTORING = "refactoring"
    BUG_FIXING = "bug_fixing"
    CODE_EXECUTION = "code_execution"
    TESTING = "testing"
    VERIFICATION = "verification"
    AUTONOMOUS_EXECUTION = "autonomous_execution"
    DEBUGGING = "debugging"
    CODE_REVIEW = "code_review"
    ANALYSIS = "analysis"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    PUBLISHED = "published"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"
    TIMEOUT = "timeout"
    OFFLINE = "offline"
    SKIPPED = "skipped"


class AgentName(str, Enum):
    """The four agent backends the system can dispatch to."""
    OPENHANDS = "openhands"
    AIDER = "aider"
    BOLT = "bolt"
    REPLIT = "replit"


class Complexity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ── Helper ────────────────────────────────────────────────────────────────────

def _utcnow() -> str:
    """ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


# ── Workflow Contract ──────────────────────────────────────────────────────────

@dataclass
class WorkflowStep:
    """A single step inside a workflow definition.

    Maps 1:1 to the step objects in ``policies/workflow-policy.json``.
    """
    agent: str
    action: str
    timeout: int = 300
    fallback: Optional[str] = None
    max_retries: int = 2
    validation: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent": self.agent,
            "action": self.action,
            "timeout": self.timeout,
            "fallback": self.fallback,
            "max_retries": self.max_retries,
            "validation": self.validation,
        }


@dataclass
class WorkflowContract:
    """Canonical description of a workflow submitted to the orchestrator.

    This is the *contract* the orchestrator expects: any workflow that
    conforms to this dataclass will be accepted and dispatched.
    """
    id: str = field(default_factory=_uuid)
    type: str = ""
    status: str = WorkflowStatus.PENDING.value
    payload: Dict[str, Any] = field(default_factory=dict)
    steps: List[WorkflowStep] = field(default_factory=list)
    phases: List[str] = field(default_factory=lambda: ["context", "plan", "execute", "verify", "learn"])
    results: List[Dict[str, Any]] = field(default_factory=list)
    plan: Optional[Dict[str, Any]] = None
    verification: Optional[Dict[str, Any]] = None
    complexity: str = Complexity.MEDIUM.value
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)

    # ── Factory helpers ───────────────────────────────────────────────────

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WorkflowContract":
        """Build a WorkflowContract from a raw dict (e.g. JSON request body)."""
        steps_raw = data.get("steps", [])
        steps = [WorkflowStep(**s) if isinstance(s, dict) else s for s in steps_raw]
        return cls(
            id=data.get("id", _uuid()),
            type=data.get("type", ""),
            status=data.get("status", WorkflowStatus.PENDING.value),
            payload=data.get("payload", {}),
            steps=steps,
            phases=data.get("phases", ["context", "plan", "execute", "verify", "learn"]),
            results=data.get("results", []),
            plan=data.get("plan"),
            verification=data.get("verification"),
            complexity=data.get("complexity", Complexity.MEDIUM.value),
            created_at=data.get("created_at", _utcnow()),
            updated_at=data.get("updated_at", _utcnow()),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "status": self.status,
            "payload": self.payload,
            "steps": [s.to_dict() if isinstance(s, WorkflowStep) else s for s in self.steps],
            "phases": self.phases,
            "results": self.results,
            "plan": self.plan,
            "verification": self.verification,
            "complexity": self.complexity,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def mark_running(self) -> None:
        self.status = WorkflowStatus.RUNNING.value
        self.updated_at = _utcnow()

    def mark_completed(self) -> None:
        self.status = WorkflowStatus.COMPLETED.value
        self.updated_at = _utcnow()

    def mark_failed(self) -> None:
        self.status = WorkflowStatus.FAILED.value
        self.updated_at = _utcnow()


# ── Task Contract ────────────────────────────────────────────────────────────

@dataclass
class TaskContract:
    """A single unit of work dispatched to an agent.

    The orchestrator creates a TaskContract for each workflow step and
    hands it to the selected agent adapter via ``agent.execute(task, context)``.
    """
    id: str = field(default_factory=_uuid)
    workflow_id: str = ""
    action: str = ""
    agent: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)
    status: str = TaskStatus.QUEUED.value
    timeout: int = 300
    max_retries: int = 2
    attempt: int = 0
    fallback: Optional[str] = None
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = field(default_factory=_utcnow)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TaskContract":
        return cls(
            id=data.get("id", _uuid()),
            workflow_id=data.get("workflow_id", ""),
            action=data.get("action", ""),
            agent=data.get("agent", ""),
            payload=data.get("payload", {}),
            context=data.get("context", {}),
            dependencies=data.get("dependencies", []),
            status=data.get("status", TaskStatus.QUEUED.value),
            timeout=data.get("timeout", 300),
            max_retries=data.get("max_retries", 2),
            attempt=data.get("attempt", 0),
            fallback=data.get("fallback"),
            created_at=data.get("created_at", _utcnow()),
            updated_at=data.get("updated_at", _utcnow()),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "workflow_id": self.workflow_id,
            "action": self.action,
            "agent": self.agent,
            "payload": self.payload,
            "context": self.context,
            "dependencies": self.dependencies,
            "status": self.status,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "attempt": self.attempt,
            "fallback": self.fallback,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def is_terminal(self) -> bool:
        """True if the task has reached a final state."""
        return self.status in (
            TaskStatus.SUCCESS.value,
            TaskStatus.ERROR.value,
            TaskStatus.TIMEOUT.value,
            TaskStatus.SKIPPED.value,
        )


# ── Agent Contract ───────────────────────────────────────────────────────────

@dataclass
class AgentCapability:
    """Describes what an agent can and cannot do.

    Mirrors the ``agent_boundaries`` section of ``policies/routing-policy.json``
    and the ``AGENT_CAPABILITIES`` table in ``orchestrator/dispatcher.py``.
    """
    agent_id: str
    allowed_actions: List[str] = field(default_factory=list)
    can_create_files: bool = False
    can_edit_existing: bool = False
    max_concurrent: int = 1
    context_limit: int = 20000
    fallback: Optional[str] = None

    def can_handle(self, action: str) -> bool:
        return action in self.allowed_actions


@dataclass
class AgentContract:
    """The contract every agent adapter in the system must fulfill.

    This dataclass is the *declarative* description; the *behavioural*
    contract is defined by ``agents.base_agent.BaseAgent`` (abstract
    ``execute`` + ``health_check`` methods).  Together they form the
    complete agent contract.
    """
    agent_id: str
    endpoint: str = ""
    capabilities: List[str] = field(default_factory=list)
    status: str = "idle"
    healthy: bool = False
    task_count: int = 0
    error_count: int = 0
    current_task: Optional[str] = None
    last_health_check: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentContract":
        return cls(
            agent_id=data.get("agent_id", ""),
            endpoint=data.get("endpoint", ""),
            capabilities=data.get("capabilities", []),
            status=data.get("status", "idle"),
            healthy=data.get("healthy", False),
            task_count=data.get("task_count", 0),
            error_count=data.get("error_count", 0),
            current_task=data.get("current_task"),
            last_health_check=data.get("last_health_check"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "endpoint": self.endpoint,
            "capabilities": self.capabilities,
            "status": self.status,
            "healthy": self.healthy,
            "task_count": self.task_count,
            "error_count": self.error_count,
            "current_task": self.current_task,
            "last_health_check": self.last_health_check,
        }


# ── Pre-built capability registry ─────────────────────────────────────────────

AGENT_CAPABILITIES: Dict[str, AgentCapability] = {
    AgentName.BOLT.value: AgentCapability(
        agent_id=AgentName.BOLT.value,
        allowed_actions=["scaffold", "generate", "prototype"],
        can_create_files=True,
        can_edit_existing=False,
        max_concurrent=1,
        context_limit=20000,
        fallback=AgentName.AIDER.value,
    ),
    AgentName.AIDER.value: AgentCapability(
        agent_id=AgentName.AIDER.value,
        allowed_actions=["edit", "refactor", "fix", "patch"],
        can_create_files=False,
        can_edit_existing=True,
        max_concurrent=2,
        context_limit=30000,
        fallback=AgentName.OPENHANDS.value,
    ),
    AgentName.OPENHANDS.value: AgentCapability(
        agent_id=AgentName.OPENHANDS.value,
        allowed_actions=["analyze", "diagnose", "review", "execute", "debug"],
        can_create_files=True,
        can_edit_existing=True,
        max_concurrent=1,
        context_limit=60000,
        fallback=None,
    ),
    AgentName.REPLIT.value: AgentCapability(
        agent_id=AgentName.REPLIT.value,
        allowed_actions=["test", "verify", "run", "preview"],
        can_create_files=False,
        can_edit_existing=False,
        max_concurrent=2,
        context_limit=10000,
        fallback=AgentName.OPENHANDS.value,
    ),
}


__all__ = [
    "WorkflowType",
    "WorkflowStatus",
    "TaskType",
    "TaskStatus",
    "AgentName",
    "Complexity",
    "WorkflowStep",
    "WorkflowContract",
    "TaskContract",
    "AgentCapability",
    "AgentContract",
    "AGENT_CAPABILITIES",
]
