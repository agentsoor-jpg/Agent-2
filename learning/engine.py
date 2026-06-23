"""Learning engine — learns from past execution results to improve future decisions.

Tracks success/failure rates per agent, per action type, and per task pattern.
Uses this data to recommend the best agent for a given task and to adjust
retry strategies.
"""

import os
import json
import time
import logging
from pathlib import Path
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__)

DATA_PATH = os.getenv("LEARNING_DATA_PATH", "state/learning.json")


class LearningEngine:
    """Learns from execution history to improve agent selection and retry strategies."""

    def __init__(self, data_path: str | None = None) -> None:
        self._path = Path(data_path or DATA_PATH)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._records: list[dict[str, Any]] = []
        self._stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "total": 0,
            "success": 0,
            "failed": 0,
            "total_duration": 0,
            "retries": 0,
        })
        self._load()

    def record_execution(
        self,
        agent_id: str,
        action: str,
        success: bool,
        duration_s: float,
        retries: int = 0,
        task_pattern: str = "",
    ) -> None:
        """Record an execution result for learning."""
        record = {
            "agent_id": agent_id,
            "action": action,
            "success": success,
            "duration_s": duration_s,
            "retries": retries,
            "task_pattern": task_pattern,
            "timestamp": time.time(),
        }
        self._records.append(record)

        # Update stats
        key = f"{agent_id}:{action}"
        stats = self._stats[key]
        stats["total"] += 1
        if success:
            stats["success"] += 1
        else:
            stats["failed"] += 1
        stats["total_duration"] += duration_s
        stats["retries"] += retries

        self._save()
        logger.debug("Recorded execution: %s (success=%s)", key, success)

    def get_agent_score(self, agent_id: str, action: str = "") -> dict[str, Any]:
        """Get performance score for an agent on a given action."""
        if action:
            key = f"{agent_id}:{action}"
            stats = self._stats.get(key, {})
        else:
            # Aggregate all actions for this agent
            stats = {"total": 0, "success": 0, "failed": 0, "total_duration": 0, "retries": 0}
            for k, v in self._stats.items():
                if k.startswith(f"{agent_id}:"):
                    for sk, sv in v.items():
                        stats[sk] = stats.get(sk, 0) + sv

        total = stats.get("total", 0)
        if total == 0:
            return {
                "agent_id": agent_id,
                "action": action,
                "total": 0,
                "success_rate": 0,
                "avg_duration": 0,
                "avg_retries": 0,
                "confidence": "none",
            }

        success_rate = stats["success"] / total
        avg_duration = stats["total_duration"] / total
        avg_retries = stats["retries"] / total

        if total >= 10:
            confidence = "high"
        elif total >= 3:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "agent_id": agent_id,
            "action": action,
            "total": total,
            "success_rate": round(success_rate, 4),
            "avg_duration": round(avg_duration, 3),
            "avg_retries": round(avg_retries, 2),
            "confidence": confidence,
        }

    def recommend_agent(self, action: str, candidates: list[str]) -> dict[str, Any]:
        """Recommend the best agent for a given action based on historical data."""
        if not candidates:
            return {"recommended": None, "reason": "No candidates"}

        scores = []
        for agent_id in candidates:
            score = self.get_agent_score(agent_id, action)
            scores.append(score)

        # Sort by success_rate (desc), then by avg_duration (asc)
        scores.sort(key=lambda s: (-s["success_rate"], s["avg_duration"]))

        best = scores[0]
        return {
            "recommended": best["agent_id"],
            "score": best,
            "alternatives": scores[1:],
            "reason": f"Best success rate ({best['success_rate']}) with {best['total']} executions",
        }

    def get_all_stats(self) -> dict[str, dict[str, Any]]:
        """Get all collected statistics."""
        return {k: dict(v) for k, v in self._stats.items()}

    def get_history(self, limit: int = 50) -> list[dict[str, Any]]:
        """Get recent execution records."""
        return self._records[-limit:]

    def _load(self) -> None:
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text())
                self._records = data.get("records", [])
                self._stats = defaultdict(lambda: {
                    "total": 0, "success": 0, "failed": 0, "total_duration": 0, "retries": 0,
                })
                for k, v in data.get("stats", {}).items():
                    self._stats[k] = v
            except (json.JSONDecodeError, IOError) as exc:
                logger.warning("Failed to load learning data: %s", exc)

    def _save(self) -> None:
        try:
            data = {
                "records": self._records[-1000:],  # Keep last 1000
                "stats": {k: dict(v) for k, v in self._stats.items()},
            }
            self._path.write_text(json.dumps(data, indent=2))
        except IOError as exc:
            logger.error("Failed to save learning data: %s", exc)


learning_engine = LearningEngine()
