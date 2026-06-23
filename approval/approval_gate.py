"""Approval gate — human-in-the-loop approval with expiration and event hooks.

Manages approval requests, tracks their status, emits events on decisions,
and auto-expires stale requests. Integrates with the event bus for notifications.
"""

import os
import uuid
import time
import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Callable

logger = logging.getLogger(__name__)

DEFAULT_TTL = int(os.getenv("APPROVAL_TTL", "3600"))  # 1 hour default


class ApprovalGate:
    """Gate for human approval of workflow steps."""

    def __init__(self, event_bus: Any = None, ttl: int = DEFAULT_TTL) -> None:
        self._pending: dict[str, dict[str, Any]] = {}
        self._history: list[dict[str, Any]] = []
        self._hooks: list[Callable[[dict[str, Any]], None]] = []
        self._event_bus = event_bus
        self._ttl = ttl

    def request_approval(
        self,
        question: str,
        options: list[str] | None = None,
        workflow_id: str = "",
        task_id: str = "",
        context: dict[str, Any] | None = None,
        ttl: int | None = None,
    ) -> dict[str, Any]:
        """Create a new approval request."""
        approval_id = uuid.uuid4().hex[:16]
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl or self._ttl)

        record = {
            "id": approval_id,
            "question": question,
            "options": options or ["approve", "deny"],
            "workflow_id": workflow_id,
            "task_id": task_id,
            "context": context or {},
            "status": "pending",
            "decision": "",
            "decided_by": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": expires_at.isoformat(),
        }

        self._pending[approval_id] = record
        logger.info("Approval request created: %s — '%s'", approval_id, question[:80])

        self._emit("approval:requested", record)
        return record

    def approve(
        self,
        approval_id: str,
        decided_by: str = "user",
        decision: str = "approve",
        note: str = "",
    ) -> dict[str, Any]:
        """Approve a pending request."""
        record = self._pending.get(approval_id)
        if record is None:
            return {"success": False, "error": "Approval request not found"}

        if record["status"] != "pending":
            return {"success": False, "error": f"Approval already {record['status']}"}

        if self._is_expired(record):
            self._expire(approval_id)
            return {"success": False, "error": "Approval request has expired"}

        record["status"] = "approved"
        record["decision"] = decision
        record["decided_by"] = decided_by
        record["note"] = note
        record["decided_at"] = datetime.now(timezone.utc).isoformat()

        self._archive(approval_id)
        logger.info("Approval %s approved by %s", approval_id, decided_by)
        self._emit("approval:approved", record)
        return {"success": True, "approval": record}

    def deny(
        self,
        approval_id: str,
        decided_by: str = "user",
        reason: str = "",
    ) -> dict[str, Any]:
        """Deny a pending request."""
        record = self._pending.get(approval_id)
        if record is None:
            return {"success": False, "error": "Approval request not found"}

        if record["status"] != "pending":
            return {"success": False, "error": f"Approval already {record['status']}"}

        if self._is_expired(record):
            self._expire(approval_id)
            return {"success": False, "error": "Approval request has expired"}

        record["status"] = "denied"
        record["decision"] = "deny"
        record["decided_by"] = decided_by
        record["reason"] = reason
        record["decided_at"] = datetime.now(timezone.utc).isoformat()

        self._archive(approval_id)
        logger.info("Approval %s denied by %s: %s", approval_id, decided_by, reason)
        self._emit("approval:denied", record)
        return {"success": True, "approval": record}

    def get_pending(self) -> list[dict[str, Any]]:
        """Get all pending approval requests (auto-expires stale ones)."""
        self._cleanup_expired()
        return list(self._pending.values())

    def get_history(self, limit: int = 50) -> list[dict[str, Any]]:
        """Get approval history."""
        return self._history[-limit:]

    def add_hook(self, hook: Callable[[dict[str, Any]], None]) -> None:
        """Register a hook to be called on approval state changes."""
        self._hooks.append(hook)

    def _is_expired(self, record: dict[str, Any]) -> bool:
        expires_at = datetime.fromisoformat(record["expires_at"])
        return datetime.now(timezone.utc) > expires_at

    def _expire(self, approval_id: str) -> None:
        record = self._pending.get(approval_id)
        if record is None:
            return
        record["status"] = "expired"
        record["decided_at"] = datetime.now(timezone.utc).isoformat()
        self._archive(approval_id)
        self._emit("approval:expired", record)

    def _cleanup_expired(self) -> None:
        """Expire any stale pending approvals."""
        for approval_id in list(self._pending.keys()):
            record = self._pending.get(approval_id)
            if record and self._is_expired(record):
                self._expire(approval_id)

    def _archive(self, approval_id: str) -> None:
        record = self._pending.pop(approval_id, None)
        if record:
            self._history.append(record)

    def _emit(self, event_type: str, data: dict[str, Any]) -> None:
        """Emit event to hooks and event bus."""
        for hook in self._hooks:
            try:
                hook({"event_type": event_type, "data": data})
            except Exception:
                logger.exception("Approval hook failed")

        if self._event_bus:
            try:
                if hasattr(self._event_bus, "publish"):
                    result = self._event_bus.publish(event_type, data)
                    import asyncio
                    if asyncio.iscoroutine(result):
                        # Fire-and-forget in event loop if running
                        try:
                            loop = asyncio.get_event_loop()
                            loop.create_task(result)
                        except RuntimeError:
                            asyncio.run(result)
            except Exception:
                logger.exception("Failed to emit approval event to bus")


approval_gate = ApprovalGate()
