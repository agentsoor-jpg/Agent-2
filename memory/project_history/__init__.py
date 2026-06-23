"""
Project History — tracks execution outcomes for learning and analytics.

``ProjectHistory`` records the full lifecycle of every workflow the
orchestrator runs: what was requested, which agents were used, how long
each step took, whether it succeeded or failed, and what was learned.
This data feeds back into future workflows via the *context* and *learn*
phases, enabling the system to improve over time.

Storage layout::

    <base_dir>/
        records/
            <workflow_id>.json   # one record per workflow
        index.json               # workflow_id → summary metadata

The index is kept in memory after load for fast lookups; records are
loaded on demand to avoid holding all history in memory.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from memory.core import MemoryItem, MemoryType


# ── Defaults ───────────────────────────────────────────────────────────────────

DEFAULT_BASE_DIR = Path("memory/data/project_history")


# ── Record structure ──────────────────────────────────────────────────────────

class HistoryRecord:
    """A single workflow execution record.

    This is a lightweight wrapper around a dict that provides typed
    accessors and convenience methods for updating the record as a
    workflow progresses.
    """

    def __init__(self, data: Optional[Dict[str, Any]] = None):
        data = data or {}
        self.id: str = data.get("id", str(uuid.uuid4()))
        self.workflow_type: str = data.get("workflow_type", "")
        self.status: str = data.get("status", "pending")
        self.requirements: str = data.get("requirements", "")
        self.stack: str = data.get("stack", "")
        self.mode: str = data.get("mode", "safe")
        self.complexity: str = data.get("complexity", "medium")
        self.steps: List[Dict[str, Any]] = data.get("steps", [])
        self.results: List[Dict[str, Any]] = data.get("results", [])
        self.learnings: List[str] = data.get("learnings", [])
        self.patterns: List[str] = data.get("patterns", [])
        self.decisions: List[str] = data.get("decisions", [])
        self.errors: List[Dict[str, Any]] = data.get("errors", [])
        self.duration_s: float = data.get("duration_s", 0.0)
        self.success: bool = data.get("success", False)
        self.created_at: float = data.get("created_at", time.time())
        self.completed_at: Optional[float] = data.get("completed_at")

    # ── Step management ────────────────────────────────────────────────────

    def add_step_result(self, result: Dict[str, Any]) -> None:
        """Record the result of a single workflow step."""
        self.results.append(result)
        if result.get("status") in ("error", "timeout", "offline"):
            self.errors.append({
                "step": result.get("step_index"),
                "agent": result.get("agent_id") or result.get("step_agent"),
                "action": result.get("action"),
                "error": result.get("error", result.get("summary", "")),
                "at": time.time(),
            })

    def mark_completed(self, success: bool, duration_s: float) -> None:
        """Mark the workflow as finished."""
        self.status = "completed" if success else "failed"
        self.success = success
        self.duration_s = duration_s
        self.completed_at = time.time()

    def add_learning(self, learning: str) -> None:
        """Record a learning extracted during the 'learn' phase."""
        if learning and learning not in self.learnings:
            self.learnings.append(learning)

    def add_pattern(self, pattern: str) -> None:
        """Record a reusable pattern discovered during execution."""
        if pattern and pattern not in self.patterns:
            self.patterns.append(pattern)

    def add_decision(self, decision: str) -> None:
        """Record an architectural or design decision."""
        if decision and decision not in self.decisions:
            self.decisions.append(decision)

    # ── Serialisation ──────────────────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "workflow_type": self.workflow_type,
            "status": self.status,
            "requirements": self.requirements,
            "stack": self.stack,
            "mode": self.mode,
            "complexity": self.complexity,
            "steps": self.steps,
            "results": self.results,
            "learnings": self.learnings,
            "patterns": self.patterns,
            "decisions": self.decisions,
            "errors": self.errors,
            "duration_s": self.duration_s,
            "success": self.success,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HistoryRecord":
        return cls(data)

    def summary(self) -> Dict[str, Any]:
        """Return a compact summary (no step results)."""
        return {
            "id": self.id,
            "workflow_type": self.workflow_type,
            "status": self.status,
            "success": self.success,
            "complexity": self.complexity,
            "steps_count": len(self.results),
            "errors_count": len(self.errors),
            "learnings_count": len(self.learnings),
            "duration_s": self.duration_s,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


# ── Project History Tracker ───────────────────────────────────────────────────

class ProjectHistory:
    """Tracks and persists workflow execution outcomes.

    Args:
        base_dir: Root directory for history storage.  Defaults to
            ``memory/data/project_history``.
    """

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir) if base_dir else DEFAULT_BASE_DIR
        self.records_dir = self.base_dir / "records"
        self.index_file = self.base_dir / "index.json"
        self._lock = threading.RLock()
        self._index: Dict[str, Dict[str, Any]] = {}
        self._ensure_dirs()
        self._load_index()

    # ── Internal helpers ──────────────────────────────────────────────────

    def _ensure_dirs(self) -> None:
        self.records_dir.mkdir(parents=True, exist_ok=True)

    def _load_index(self) -> None:
        if self.index_file.exists():
            try:
                self._index = json.loads(self.index_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._index = {}
        else:
            self._index = {}

    def _save_index(self) -> None:
        self._ensure_dirs()
        self._atomic_write(self.index_file, json.dumps(self._index, indent=2, default=str))

    def _atomic_write(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp_path, path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _record_path(self, workflow_id: str) -> Path:
        return self.records_dir / f"{workflow_id}.json"

    # ── Public API ─────────────────────────────────────────────────────────

    def record_start(
        self,
        workflow_id: str,
        workflow_type: str,
        requirements: str = "",
        stack: str = "",
        mode: str = "safe",
        complexity: str = "medium",
        steps: Optional[List[Dict[str, Any]]] = None,
    ) -> HistoryRecord:
        """Create a new history record when a workflow starts."""
        record = HistoryRecord({
            "id": workflow_id,
            "workflow_type": workflow_type,
            "status": "running",
            "requirements": requirements,
            "stack": stack,
            "mode": mode,
            "complexity": complexity,
            "steps": steps or [],
            "created_at": time.time(),
        })
        with self._lock:
            self._persist_record(record)
            self._index[workflow_id] = record.summary()
            self._save_index()
        return record

    def record_step(self, workflow_id: str, result: Dict[str, Any]) -> None:
        """Record the outcome of a single step within a workflow."""
        with self._lock:
            record = self.load(workflow_id)
            if record is None:
                return
            record.add_step_result(result)
            self._persist_record(record)
            self._index[workflow_id] = record.summary()
            self._save_index()

    def record_completion(
        self,
        workflow_id: str,
        success: bool,
        duration_s: float,
        learnings: Optional[List[str]] = None,
        patterns: Optional[List[str]] = None,
    ) -> Optional[HistoryRecord]:
        """Mark a workflow as completed and record any learnings/patterns."""
        with self._lock:
            record = self.load(workflow_id)
            if record is None:
                return None
            record.mark_completed(success, duration_s)
            if learnings:
                for l in learnings:
                    record.add_learning(l)
            if patterns:
                for p in patterns:
                    record.add_pattern(p)
            self._persist_record(record)
            self._index[workflow_id] = record.summary()
            self._save_index()
            return record

    def record_learning(self, workflow_id: str, learning: str) -> None:
        """Add a learning to an existing record."""
        with self._lock:
            record = self.load(workflow_id)
            if record is None:
                return
            record.add_learning(learning)
            self._persist_record(record)

    def record_decision(self, workflow_id: str, decision: str) -> None:
        """Add a decision to an existing record."""
        with self._lock:
            record = self.load(workflow_id)
            if record is None:
                return
            record.add_decision(decision)
            self._persist_record(record)

    def load(self, workflow_id: str) -> Optional[HistoryRecord]:
        """Load a full history record by workflow ID."""
        with self._lock:
            path = self._record_path(workflow_id)
            if not path.exists():
                return None
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return HistoryRecord.from_dict(data)
            except (json.JSONDecodeError, OSError):
                return None

    def list_records(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """List workflow summaries, most recent first."""
        with self._lock:
            summaries = sorted(
                self._index.values(),
                key=lambda s: s.get("created_at", 0),
                reverse=True,
            )
            return summaries[offset:offset + limit]

    def list_by_type(self, workflow_type: str) -> List[Dict[str, Any]]:
        """List all records of a given workflow type."""
        with self._lock:
            return [
                s for s in self._index.values()
                if s.get("workflow_type") == workflow_type
            ]

    def list_failures(self, limit: int = 20) -> List[Dict[str, Any]]:
        """List recent failed workflows (for debugging / post-mortem)."""
        with self._lock:
            failures = [
                s for s in self._index.values()
                if not s.get("success", False) and s.get("status") == "failed"
            ]
            failures.sort(key=lambda s: s.get("created_at", 0), reverse=True)
            return failures[:limit]

    def get_learnings(self, workflow_type: Optional[str] = None) -> List[str]:
        """Aggregate all learnings across records, optionally filtered by type."""
        learnings: List[str] = []
        with self._lock:
            for summary in self._index.values():
                if workflow_type and summary.get("workflow_type") != workflow_type:
                    continue
                record = self.load(summary["id"])
                if record:
                    for l in record.learnings:
                        if l not in learnings:
                            learnings.append(l)
        return learnings

    def get_patterns(self, workflow_type: Optional[str] = None) -> List[str]:
        """Aggregate all patterns across records."""
        patterns: List[str] = []
        with self._lock:
            for summary in self._index.values():
                if workflow_type and summary.get("workflow_type") != workflow_type:
                    continue
                record = self.load(summary["id"])
                if record:
                    for p in record.patterns:
                        if p not in patterns:
                            patterns.append(p)
        return patterns

    def get_stats(self) -> Dict[str, Any]:
        """Return aggregate statistics across all records."""
        with self._lock:
            total = len(self._index)
            successes = sum(1 for s in self._index.values() if s.get("success"))
            failures = total - successes
            by_type: Dict[str, int] = {}
            for s in self._index.values():
                wt = s.get("workflow_type", "unknown")
                by_type[wt] = by_type.get(wt, 0) + 1
            avg_duration = 0.0
            durations = [s.get("duration_s", 0) for s in self._index.values() if s.get("duration_s")]
            if durations:
                avg_duration = sum(durations) / len(durations)
            return {
                "total_workflows": total,
                "successful": successes,
                "failed": failures,
                "success_rate": round(successes / total, 4) if total else 0.0,
                "avg_duration_s": round(avg_duration, 2),
                "by_type": by_type,
            }

    def delete(self, workflow_id: str) -> bool:
        """Delete a history record."""
        with self._lock:
            if workflow_id not in self._index:
                return False
            path = self._record_path(workflow_id)
            if path.exists():
                path.unlink()
            del self._index[workflow_id]
            self._save_index()
            return True

    def _persist_record(self, record: HistoryRecord) -> None:
        path = self._record_path(record.id)
        self._atomic_write(path, json.dumps(record.to_dict(), indent=2, default=str))


__all__ = ["HistoryRecord", "ProjectHistory"]
