"""SQLAlchemy ORM models for the AI Engineering OS.

Models: Workflow, Task, Execution, AgentLog, Approval, MemoryEntry.
Uses SQLAlchemy 2.0 declarative style with async-compatible session.
"""

import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean, DateTime, JSON,
    ForeignKey, Enum as SAEnum, Index,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def _uuid() -> str:
    return uuid.uuid4().hex[:16]


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class WorkflowStatus(enum.Enum):
    pending = "pending"
    planning = "planning"
    executing = "executing"
    assembling = "assembling"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class TaskStatus(enum.Enum):
    queued = "queued"
    assigned = "assigned"
    running = "running"
    success = "success"
    failed = "failed"
    skipped = "skipped"


class ApprovalStatus(enum.Enum):
    pending = "pending"
    approved = "approved"
    denied = "denied"
    expired = "expired"


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(String(16), primary_key=True, default=_uuid)
    goal = Column(Text, nullable=False)
    status = Column(SAEnum(WorkflowStatus, values_callable=lambda x: [e.value for e in x]), default=WorkflowStatus.pending.value, nullable=False)
    context = Column(JSON, default=dict)
    result = Column(JSON, default=dict)
    created_at = Column(DateTime, default=_now, nullable=False)
    updated_at = Column(DateTime, default=_now, onupdate=_now, nullable=False)

    tasks = relationship("Task", back_populates="workflow", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_workflow_status", "status"),)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(String(16), primary_key=True, default=_uuid)
    workflow_id = Column(String(16), ForeignKey("workflows.id"), nullable=False)
    agent_id = Column(String(64), nullable=False)
    action = Column(String(128), nullable=False)
    payload = Column(JSON, default=dict)
    status = Column(SAEnum(TaskStatus, values_callable=lambda x: [e.value for e in x]), default=TaskStatus.queued.value, nullable=False)
    result = Column(JSON, default=dict)
    dependencies = Column(JSON, default=list)
    retry_count = Column(Integer, default=0)
    duration_s = Column(Float, default=0)
    error = Column(Text, default="")
    created_at = Column(DateTime, default=_now, nullable=False)
    updated_at = Column(DateTime, default=_now, onupdate=_now, nullable=False)

    workflow = relationship("Workflow", back_populates="tasks")

    __table_args__ = (
        Index("ix_task_workflow", "workflow_id"),
        Index("ix_task_status", "status"),
        Index("ix_task_agent", "agent_id"),
    )


class Execution(Base):
    __tablename__ = "executions"

    id = Column(String(16), primary_key=True, default=_uuid)
    task_id = Column(String(16), ForeignKey("tasks.id"), nullable=False)
    agent_id = Column(String(64), nullable=False)
    status = Column(String(32), default="running", nullable=False)
    stdout = Column(Text, default="")
    stderr = Column(Text, default="")
    exit_code = Column(Integer, default=0)
    modified_files = Column(JSON, default=list)
    duration_s = Column(Float, default=0)
    started_at = Column(DateTime, default=_now, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    __table_args__ = (Index("ix_execution_task", "task_id"),)


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(String(16), primary_key=True, default=_uuid)
    agent_id = Column(String(64), nullable=False)
    level = Column(String(16), default="info", nullable=False)
    message = Column(Text, nullable=False)
    extra_data = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=_now, nullable=False)

    __table_args__ = (
        Index("ix_log_agent", "agent_id"),
        Index("ix_log_created", "created_at"),
    )


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(String(16), primary_key=True, default=_uuid)
    workflow_id = Column(String(16), ForeignKey("workflows.id"), nullable=True)
    task_id = Column(String(16), ForeignKey("tasks.id"), nullable=True)
    question = Column(Text, nullable=False)
    options = Column(JSON, default=list)
    status = Column(SAEnum(ApprovalStatus, values_callable=lambda x: [e.value for e in x]), default=ApprovalStatus.pending.value, nullable=False)
    decision = Column(Text, default="")
    decided_by = Column(String(128), default="")
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now, nullable=False)
    decided_at = Column(DateTime, nullable=True)

    __table_args__ = (Index("ix_approval_status", "status"),)


class MemoryEntry(Base):
    __tablename__ = "memory_entries"

    id = Column(String(16), primary_key=True, default=_uuid)
    category = Column(String(64), nullable=False)
    key = Column(String(256), nullable=False)
    value = Column(JSON, nullable=False)
    embedding = Column(JSON, default=list)
    relevance = Column(Float, default=0)
    access_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=_now, nullable=False)
    updated_at = Column(DateTime, default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        Index("ix_memory_category", "category"),
        Index("ix_memory_key", "key"),
    )
