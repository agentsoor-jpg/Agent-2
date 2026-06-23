"""Unit tests for state store."""
import pytest
from core.state.state_store import StateStore


class TestStateStore:
    def test_save_and_load(self):
        store = StateStore()
        store.save("test", "key1", {"value": 42})
        result = store.load("test", "key1")
        assert result is not None
        assert result["value"] == 42

    def test_load_nonexistent(self):
        store = StateStore()
        result = store.load("test", "nonexistent")
        assert result is None

    def test_delete(self):
        store = StateStore()
        store.save("test", "key1", {"value": 42})
        assert store.delete("test", "key1")
        assert store.load("test", "key1") is None

    def test_list_keys(self):
        store = StateStore()
        store.save("test", "key1", {"v": 1})
        store.save("test", "key2", {"v": 2})
        keys = store.list_keys("test")
        assert "key1" in keys
        assert "key2" in keys

    def test_workflow_state(self):
        store = StateStore()
        store.save_workflow_state("wf1", {"status": "executing", "tasks": ["t1", "t2"]})
        state = store.load_workflow_state("wf1")
        assert state is not None
        assert state["status"] == "executing"
        assert "updated_at" in state

    def test_task_state(self):
        store = StateStore()
        store.save_task_state("t1", {"status": "running", "agent": "openhands"})
        state = store.load_task_state("t1")
        assert state is not None
        assert state["agent"] == "openhands"

    def test_health_check(self):
        store = StateStore()
        health = store.health_check()
        assert "redis" in health
        assert "memory_fallback" in health
