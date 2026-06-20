"""
Coordination Manager - Manages task and file ownership to prevent conflicts
"""
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import threading


class OwnershipState(Enum):
    FREE = "free"
    OWNED = "owned"
    MERGE_SAFE = "merge_safe"


@dataclass
class TaskOwnership:
    task_id: str
    owner: str
    state: OwnershipState = OwnershipState.OWNED
    locked_files: List[str] = field(default_factory=list)


@dataclass
class ConflictInfo:
    conflict_type: str
    involved_tasks: List[str]
    involved_files: List[str]
    message: str


class CoordinationManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._task_ownership: Dict[str, TaskOwnership] = {}
        self._file_ownership: Dict[str, str] = {}
        self._merge_safe_files: Set[str] = set()
        self._dependencies: Dict[str, List[str]] = {}
    
    def reserve_task(self, task_id: str, agent_id: str, files: List[str] = None) -> Tuple[bool, Optional[str]]:
        with self._lock:
            if task_id in self._task_ownership:
                return False, f"Task {task_id} already reserved"
            
            if files:
                for f in files:
                    if f in self._file_ownership and f not in self._merge_safe_files:
                        return False, f"File {f} already owned by {self._file_ownership[f]}"
            
            self._task_ownership[task_id] = TaskOwnership(task_id=task_id, owner=agent_id, locked_files=files or [])
            
            if files:
                for f in files:
                    self._file_ownership[f] = agent_id
            
            return True, None
    
    def release_task(self, task_id: str, agent_id: str) -> bool:
        with self._lock:
            if task_id not in self._task_ownership:
                return False
            
            ownership = self._task_ownership[task_id]
            if ownership.owner != agent_id:
                return False
            
            for f in ownership.locked_files:
                if self._file_ownership.get(f) == agent_id:
                    del self._file_ownership[f]
            
            del self._task_ownership[task_id]
            return True
    
    def can_execute(self, task_id: str, dependencies: List[str] = None) -> Tuple[bool, Optional[str]]:
        with self._lock:
            if dependencies:
                for dep_id in dependencies:
                    if dep_id in self._task_ownership:
                        dep = self._task_ownership[dep_id]
                        if dep.state == OwnershipState.OWNED:
                            return False, f"Dependency {dep_id} still owned by {dep.owner}"
            
            return True, None
    
    def detect_conflicts(self, tasks: List[Dict]) -> List[ConflictInfo]:
        conflicts = []
        with self._lock:
            for i, task in enumerate(tasks):
                for j, other in enumerate(tasks[i+1:], i+1):
                    if task.get('id') == other.get('id'):
                        continue
                    
                    task_files = set(task.get('target_files', []))
                    other_files = set(other.get('target_files', []))
                    
                    overlapping = task_files & other_files
                    if overlapping:
                        for f in overlapping:
                            if f not in self._merge_safe_files:
                                conflicts.append(ConflictInfo(
                                    conflict_type='file_overlap',
                                    involved_tasks=[task['id'], other['id']],
                                    involved_files=[f],
                                    message=f"Tasks {task['id']} and {other['id']} both target {f}"
                                ))
                    
                    task_deps = set(task.get('dependencies', []))
                    other_deps = set(other.get('dependencies', []))
                    
                    if task['id'] in other_deps and other['id'] in task_deps:
                        conflicts.append(ConflictInfo(
                            conflict_type='circular_dependency',
                            involved_tasks=[task['id'], other['id']],
                            involved_files=[],
                            message=f"Circular dependency between {task['id']} and {other['id']}"
                        ))
            
            return conflicts
    
    def mark_merge_safe(self, files: List[str]):
        with self._lock:
            self._merge_safe_files.update(files)
    
    def get_status(self) -> Dict:
        return {
            'active_tasks': len(self._task_ownership),
            'owned_files': len(self._file_ownership),
            'merge_safe_files': len(self._merge_safe_files),
            'tasks': {k: {'owner': v.owner, 'files': v.locked_files} for k, v in self._task_ownership.items()}
        }


coordination_manager = CoordinationManager()
