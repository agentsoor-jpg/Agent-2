"""Simple dependency resolver for planning tasks."""
from typing import List


def resolve_dependencies(tasks: List[dict]) -> List[dict]:
    # Very simple resolver: return tasks in given order.
    # Placeholder: implement topological sort if tasks include dependencies
    return tasks
