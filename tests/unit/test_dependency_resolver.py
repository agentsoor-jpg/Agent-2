"""Unit tests for planning/dependency_resolver.py."""
import pytest
from planning.dependency_resolver import resolve_dependencies, check_completeness, get_parallel_groups


class TestResolveDependencies:
    def test_simple_chain(self):
        tasks = [
            {"id": "a", "dependencies": []},
            {"id": "b", "dependencies": ["a"]},
            {"id": "c", "dependencies": ["b"]},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert result["order"] == ["a", "b", "c"]

    def test_parallel_tasks(self):
        tasks = [
            {"id": "a", "dependencies": []},
            {"id": "b", "dependencies": []},
            {"id": "c", "dependencies": ["a", "b"]},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert result["order"][-1] == "c"
        # a and b should be in the first level
        assert set(result["levels"][0]) == {"a", "b"}

    def test_cycle_detection(self):
        tasks = [
            {"id": "a", "dependencies": ["c"]},
            {"id": "b", "dependencies": ["a"]},
            {"id": "c", "dependencies": ["b"]},
        ]
        result = resolve_dependencies(tasks)
        assert result["has_cycle"]
        assert set(result["cycle"]) == {"a", "b", "c"}

    def test_empty_tasks(self):
        result = resolve_dependencies([])
        assert result["order"] == []
        assert not result["has_cycle"]

    def test_unknown_dependency_skipped(self):
        tasks = [
            {"id": "a", "dependencies": ["unknown"]},
            {"id": "b", "dependencies": []},
        ]
        result = resolve_dependencies(tasks)
        assert not result["has_cycle"]
        assert "a" in result["order"]
        assert "b" in result["order"]


class TestCheckCompleteness:
    def test_complete_tasks(self):
        tasks = [
            {"id": "t1", "agent_id": "openhands", "action": "execute", "dependencies": []},
            {"id": "t2", "agent_id": "aider", "action": "edit", "dependencies": ["t1"]},
        ]
        result = check_completeness(tasks)
        assert result["complete"]

    def test_missing_agent(self):
        tasks = [{"id": "t1", "action": "execute", "dependencies": []}]
        result = check_completeness(tasks)
        assert not result["complete"]
        assert any("agent_id" in e for e in result["errors"])

    def test_missing_action(self):
        tasks = [{"id": "t1", "agent_id": "openhands", "dependencies": []}]
        result = check_completeness(tasks)
        assert not result["complete"]
        assert any("action" in e for e in result["errors"])


class TestGetParallelGroups:
    def test_groups(self):
        tasks = [
            {"id": "a", "dependencies": []},
            {"id": "b", "dependencies": []},
            {"id": "c", "dependencies": ["a", "b"]},
        ]
        groups = get_parallel_groups(tasks)
        assert len(groups) >= 2
        assert set(groups[0]) == {"a", "b"}
        assert groups[-1] == ["c"]
