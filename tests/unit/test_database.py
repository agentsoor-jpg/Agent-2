"""Unit tests for database models and session."""
import pytest
from database.models import Base, Workflow, Task, Execution, AgentLog, Approval, MemoryEntry
from database.models import WorkflowStatus, TaskStatus, ApprovalStatus
from database.session import init_db, get_db, engine, SessionLocal


class TestModels:
    def test_workflow_creation(self):
        w = Workflow(goal="Build a web app")
        assert w.goal == "Build a web app"

    def test_task_creation(self):
        t = Task(workflow_id="wf123", agent_id="openhands", action="execute")
        assert t.agent_id == "openhands"

    def test_execution_creation(self):
        e = Execution(task_id="t1", agent_id="aider")
        assert e.task_id == "t1"

    def test_agent_log(self):
        log = AgentLog(agent_id="bolt", level="info", message="Started task")
        assert log.level == "info"

    def test_approval_creation(self):
        a = Approval(question="Should we proceed?")
        assert a.question == "Should we proceed?"

    def test_memory_entry(self):
        m = MemoryEntry(category="project", key="tech_stack", value={"lang": "python"})
        assert m.category == "project"


class TestSession:
    def test_init_db(self):
        init_db()

    def test_get_db_context(self):
        with get_db() as db:
            assert db is not None

    def test_workflow_crud(self):
        with get_db() as db:
            w = Workflow(goal="Test workflow")
            db.add(w)
            db.flush()
            wf_id = w.id
            assert wf_id

            # Read back
            found = db.query(Workflow).filter_by(id=wf_id).first()
            assert found is not None
            assert found.goal == "Test workflow"

            # Update
            found.status = WorkflowStatus.executing
            db.flush()
            assert found.status == WorkflowStatus.executing

            # Delete
            db.delete(found)
            db.flush()
            deleted = db.query(Workflow).filter_by(id=wf_id).first()
            assert deleted is None

    def test_workflow_with_tasks(self):
        with get_db() as db:
            w = Workflow(goal="Build API")
            db.add(w)
            db.flush()

            t1 = Task(workflow_id=w.id, agent_id="openhands", action="scaffold")
            t2 = Task(workflow_id=w.id, agent_id="aider", action="edit")
            db.add(t1)
            db.add(t2)
            db.flush()

            tasks = db.query(Task).filter_by(workflow_id=w.id).all()
            assert len(tasks) == 2

            # Cleanup
            db.query(Task).filter_by(workflow_id=w.id).delete()
            db.delete(w)
