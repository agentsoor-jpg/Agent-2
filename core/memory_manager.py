"""
Memory Manager - Manages workflow state and decision memory with resume support
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
import json
from pathlib import Path
import time


@dataclass
class WorkflowState:
    workflow_id: str
    original_goal: str
    intent: Dict = field(default_factory=dict)
    plan: Dict = field(default_factory=dict)
    subtasks: List[Dict] = field(default_factory=list)
    agent_assignments: Dict[str, str] = field(default_factory=dict)
    subtask_results: Dict[str, Any] = field(default_factory=dict)
    retries: Dict[str, int] = field(default_factory=dict)
    decisions: List[Dict] = field(default_factory=list)
    completion_state: str = "in_progress"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    current_phase: int = 1
    completed_phases: List[int] = field(default_factory=list)
    phase_status: Dict[int, str] = field(default_factory=dict)
    pending_tasks: List[str] = field(default_factory=list)
    goal_size: str = "medium"
    
    def to_dict(self) -> Dict:
        return asdict(self)


class MemoryManager:
    def __init__(self, storage_path: str = "state/workflows"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self._workflows: Dict[str, WorkflowState] = {}
        self._load_workflows()
    
    def _load_workflows(self):
        for f in self.storage_path.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                ws = WorkflowState(**data)
                self._workflows[ws.workflow_id] = ws
            except Exception:
                pass
    
    def _save_workflow(self, workflow_id: str):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.updated_at = time.time()
            (self.storage_path / f"{workflow_id}.json").write_text(json.dumps(ws.to_dict(), indent=2))
    
    def create_workflow(self, workflow_id: str, goal: str, goal_size: str = "medium") -> WorkflowState:
        ws = WorkflowState(workflow_id=workflow_id, original_goal=goal, goal_size=goal_size)
        self._workflows[workflow_id] = ws
        self._save_workflow(workflow_id)
        return ws
    
    def get_workflow_state(self, workflow_id: str) -> Optional[WorkflowState]:
        return self._workflows.get(workflow_id)
    
    def save_workflow_state(self, workflow_id: str, data: Dict):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            for key, value in data.items():
                if hasattr(ws, key):
                    setattr(ws, key, value)
            self._save_workflow(workflow_id)
    
    def append_decision(self, workflow_id: str, decision: Dict):
        if workflow_id in self._workflows:
            self._workflows[workflow_id].decisions.append(decision)
            self._save_workflow(workflow_id)
    
    def record_agent_output(self, workflow_id: str, task_id: str, output: Any):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.subtask_results[task_id] = output
            ws.pending_tasks = [t for t in ws.pending_tasks if t != task_id]
            self._save_workflow(workflow_id)
    
    def record_retry(self, workflow_id: str, task_id: str):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.retries[task_id] = ws.retries.get(task_id, 0) + 1
            self._save_workflow(workflow_id)
    
    def assign_agent(self, workflow_id: str, task_id: str, agent_id: str):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.agent_assignments[task_id] = agent_id
            self._save_workflow(workflow_id)
    
    def mark_phase_complete(self, workflow_id: str, phase_id: int, status: str = "completed"):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            if phase_id not in ws.completed_phases:
                ws.completed_phases.append(phase_id)
            ws.phase_status[phase_id] = status
            ws.current_phase = phase_id + 1
            self._save_workflow(workflow_id)
    
    def mark_phase_failed(self, workflow_id: str, phase_id: int, reason: str):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.phase_status[phase_id] = f"failed: {reason}"
            ws.current_phase = phase_id + 1
            self._save_workflow(workflow_id)
    
    def update_pending_tasks(self, workflow_id: str, tasks: List[str]):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.pending_tasks = tasks
            self._save_workflow(workflow_id)
    
    def get_resume_point(self, workflow_id: str) -> Optional[Dict]:
        ws = self._workflows.get(workflow_id)
        if not ws:
            return None
        
        return {
            "workflow_id": workflow_id,
            "current_phase": ws.current_phase,
            "completed_phases": ws.completed_phases,
            "pending_tasks": ws.pending_tasks,
            "phase_status": ws.phase_status,
            "subtask_results": ws.subtask_results
        }
    
    def find_existing_workflow(self, goal: str) -> Optional[WorkflowState]:
        goal_lower = goal.lower()
        for ws in self._workflows.values():
            if goal_lower in ws.original_goal.lower() and ws.completion_state in ["in_progress", "partial"]:
                return ws
        return None
    
    def mark_complete(self, workflow_id: str, state: str = "completed"):
        if workflow_id in self._workflows:
            ws = self._workflows[workflow_id]
            ws.completion_state = state
            self._save_workflow(workflow_id)
    
    def get_past_similar_workflows(self, goal: str, limit: int = 5) -> List[WorkflowState]:
        goal_lower = goal.lower()
        similar = []
        for ws in self._workflows.values():
            if goal_lower in ws.original_goal.lower():
                similar.append(ws)
        return sorted(similar, key=lambda x: x.updated_at, reverse=True)[:limit]
    
    def get_all_workflows(self) -> List[WorkflowState]:
        return list(self._workflows.values())


memory_manager = MemoryManager()
