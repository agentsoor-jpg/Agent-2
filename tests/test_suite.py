"""
tests/test_suite.py - Integration tests for AI Engineering OS v7.1
Tests end-to-end flows and cross-module integration.
"""

import asyncio
import json
import os
import sys
import time
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


class TestEndToEnd:
    """End-to-end integration tests."""

    def test_dependency_resolution_and_planning(self):
        """Test that dependency resolver produces correct execution order."""
        from planning.dependency_resolver import resolve_dependencies

        tasks = [
            {"id": "setup", "dependencies": []},
            {"id": "scaffold", "dependencies": ["setup"]},
            {"id": "backend", "dependencies": ["scaffold"]},
            {"id": "frontend", "dependencies": ["scaffold"]},
            {"id": "integrate", "dependencies": ["backend", "frontend"]},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert result["order"][0] == "setup"
        assert result["order"][-1] == "integrate"

    def test_state_persistence_roundtrip(self):
        """Test that state can be saved and loaded."""
        from core.state.state_store import StateStore

        store = StateStore()
        store.save("test", "e2e_key", {"status": "running", "step": 3})
        loaded = store.load("test", "e2e_key")
        assert loaded is not None
        assert loaded["status"] == "running"
        assert loaded["step"] == 3
        store.delete("test", "e2e_key")

    def test_learning_engine_records_and_recommends(self):
        """Test that learning engine can record and recommend."""
        from learning.engine import LearningEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            engine = LearningEngine(data_path=os.path.join(tmpdir, "learn.json"))
            # Record some executions
            engine.record_execution("openhands", "execute", True, 1.5)
            engine.record_execution("openhands", "execute", True, 2.0)
            engine.record_execution("aider", "execute", False, 3.0)

            # Get recommendation
            rec = engine.recommend_agent("execute", ["openhands", "aider"])
            assert rec["recommended"] == "openhands"
            assert rec["score"]["success_rate"] == 1.0

    def test_approval_workflow(self):
        """Test full approval workflow: request -> approve -> history."""
        from approval.approval_gate import ApprovalGate

        gate = ApprovalGate(ttl=60)
        # Request
        req = gate.request_approval("Deploy to production?", options=["approve", "deny"])
        assert req["status"] == "pending"

        # Approve
        result = gate.approve(req["id"], decided_by="admin")
        assert result["success"]

        # Check history
        history = gate.get_history()
        assert len(history) == 1
        assert history[0]["status"] == "approved"

    def test_monitoring_metrics_and_tracer(self):
        """Test that metrics and tracer work together."""
        from monitoring.metrics import MetricsCollector
        from monitoring.tracer import Tracer

        metrics = MetricsCollector(use_redis=False)
        tracer = Tracer(use_redis=False)

        # Simulate a task execution
        span = tracer.start_span("task_execution")
        metrics.record_task("openhands", True, 1.5)
        tracer.finish_span(span)

        # Verify metrics
        counters = metrics.get_counters()
        assert counters["tasks.total{agent=openhands}"] == 1
        assert counters["tasks.success{agent=openhands}"] == 1

        # Verify trace
        trace = tracer.get_trace(span.trace_id)
        assert len(trace) == 1
        assert trace[0]["name"] == "task_execution"

    def test_database_workflow_persistence(self):
        """Test that workflows can be persisted to the database."""
        from database.session import init_db, get_db
        from database.models import Workflow, WorkflowStatus, Task, TaskStatus

        init_db()
        with get_db() as db:
            # Create workflow
            wf = Workflow(goal="Build a REST API", status=WorkflowStatus.executing)
            db.add(wf)
            db.flush()

            # Add tasks
            t1 = Task(workflow_id=wf.id, agent_id="openhands", action="scaffold")
            t2 = Task(workflow_id=wf.id, agent_id="aider", action="edit", dependencies=[t1.id])
            db.add(t1)
            db.add(t2)
            db.flush()

            # Verify
            found = db.query(Workflow).filter_by(id=wf.id).first()
            assert found is not None
            assert found.goal == "Build a REST API"
            tasks = db.query(Task).filter_by(workflow_id=wf.id).all()
            assert len(tasks) == 2

            # Cleanup
            db.query(Task).filter_by(workflow_id=wf.id).delete()
            db.delete(found)

    def test_knowledge_base_add_and_search(self):
        """Test that knowledge base can store and retrieve entries."""
        from knowledge.knowledge_base import KnowledgeBase
        from vectorstore.chroma_adapter import ChromaAdapter

        with tempfile.TemporaryDirectory() as tmpdir:
            os.environ["CHROMA_PATH"] = tmpdir
            kb = KnowledgeBase(vectorstore=ChromaAdapter())
            kb.add("Python is a programming language", category="tech")
            kb.add("Flask is a web framework for Python", category="tech")

            results = kb.search("Python", n_results=2)
            assert results["success"]
            assert len(results["results"]) > 0


class TestModuleIntegration:
    """Test that modules integrate correctly with each other."""

    def test_planning_to_execution_flow(self):
        """Test the flow from planning to execution setup."""
        from planning.dependency_resolver import resolve_dependencies

        tasks = [
            {"id": "t1", "agent_id": "openhands", "action": "scaffold", "dependencies": []},
            {"id": "t2", "agent_id": "aider", "action": "edit", "dependencies": ["t1"]},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert len(result["order"]) == 2

    def test_monitoring_with_state_store(self):
        """Test that monitoring can use state store for persistence."""
        from monitoring.metrics import MetricsCollector
        from core.state.state_store import StateStore

        metrics = MetricsCollector(use_redis=False)
        store = StateStore()

        # Record metrics
        metrics.record_task("bolt", True, 0.5)
        report = metrics.get_report()

        # Persist to state store
        store.save("metrics", "latest", report)
        loaded = store.load("metrics", "latest")
        assert loaded is not None
        assert "counters" in loaded
