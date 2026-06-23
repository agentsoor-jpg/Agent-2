"""Smoke tests — verify core modules import and basic functionality works."""
import pytest


class TestImports:
    """Verify all core modules can be imported without errors."""

    def test_import_reasoning(self):
        from reasoning.claude_adapter import ClaudeAdapter
        from reasoning.gemini_adapter import GeminiAdapter
        from reasoning.provider_manager import ProviderManager
        assert ClaudeAdapter is not None
        assert GeminiAdapter is not None
        assert ProviderManager is not None

    def test_import_database(self):
        from database.models import Base, Workflow, Task
        from database.session import init_db, get_db
        assert Base is not None
        assert Workflow is not None
        assert Task is not None

    def test_import_git_service(self):
        from git_service.branch_manager import create_branch, is_repo
        from git_service.commit_manager import commit, stage_all
        from git_service.merge_manager import merge_branch, abort_merge
        assert create_branch is not None
        assert commit is not None
        assert merge_branch is not None

    def test_import_monitoring(self):
        from monitoring.metrics import MetricsCollector
        from monitoring.logger import StructuredLogger, get_logger
        from monitoring.tracer import Tracer
        assert MetricsCollector is not None
        assert StructuredLogger is not None
        assert Tracer is not None

    def test_import_planning(self):
        from planning.dependency_resolver import resolve_dependencies, check_completeness
        assert resolve_dependencies is not None

    def test_import_approval(self):
        from approval.approval_gate import ApprovalGate
        assert ApprovalGate is not None

    def test_import_vectorstore(self):
        from vectorstore.chroma_adapter import ChromaAdapter
        assert ChromaAdapter is not None

    def test_import_learning(self):
        from learning.engine import LearningEngine
        assert LearningEngine is not None

    def test_import_knowledge(self):
        from knowledge.knowledge_base import KnowledgeBase
        assert KnowledgeBase is not None

    def test_import_qa(self):
        from qa.test_runner import TestRunner
        assert TestRunner is not None

    def test_import_sandbox(self):
        from sandbox.docker_manager import DockerManager
        assert DockerManager is not None

    def test_import_state_store(self):
        from core.state.state_store import StateStore
        assert StateStore is not None


class TestBasicFunctionality:
    """Verify basic operations work."""

    def test_dependency_resolver(self):
        from planning.dependency_resolver import resolve_dependencies
        tasks = [
            {"id": "a", "dependencies": []},
            {"id": "b", "dependencies": ["a"]},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert result["order"] == ["a", "b"]

    def test_metrics(self):
        from monitoring.metrics import MetricsCollector
        m = MetricsCollector(use_redis=False)
        m.increment("test")
        assert m.get_counters()["test"] == 1

    def test_tracer(self):
        from monitoring.tracer import Tracer
        t = Tracer(use_redis=False)
        span = t.start_span("test")
        t.finish_span(span)
        assert span.duration_s >= 0

    def test_approval_gate(self):
        from approval.approval_gate import ApprovalGate
        gate = ApprovalGate(ttl=60)
        record = gate.request_approval("Test?")
        assert record["status"] == "pending"

    def test_learning_engine(self):
        from learning.engine import LearningEngine
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = LearningEngine(data_path=os.path.join(tmpdir, "learn.json"))
            engine.record_execution("openhands", "execute", True, 1.5)
            score = engine.get_agent_score("openhands", "execute")
            assert score["total"] == 1
            assert score["success_rate"] == 1.0

    def test_database_init(self):
        from database.session import init_db, get_db
        from database.models import Workflow, WorkflowStatus
        init_db()
        with get_db() as db:
            w = Workflow(goal="Smoke test")
            db.add(w)
            db.flush()
            assert w.id
            db.delete(w)
