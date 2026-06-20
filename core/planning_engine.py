"""
Planning Engine - Converts goals into ordered execution steps with multi-phase support
"""
import uuid
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


class TaskPriority(Enum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


class GoalSize(Enum):
    TRIVIAL = "trivial"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    PLATFORM = "platform"


@dataclass
class Subtask:
    id: str
    description: str
    target_files: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    required_capabilities: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    parallel_safe: bool = False
    estimated_duration: int = 300
    assigned_agent: Optional[str] = None
    phase_id: Optional[int] = None
    component_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "target_files": self.target_files,
            "dependencies": self.dependencies,
            "required_capabilities": self.required_capabilities,
            "status": self.status.value,
            "priority": self.priority.value,
            "parallel_safe": self.parallel_safe,
            "estimated_duration": self.estimated_duration,
            "assigned_agent": self.assigned_agent,
            "phase_id": self.phase_id,
            "component_id": self.component_id
        }


@dataclass
class Phase:
    id: int
    name: str
    description: str
    tasks: List[Subtask] = field(default_factory=list)
    dependencies: List[int] = field(default_factory=list)
    timeout_seconds: int = 1800
    status: str = "pending"
    completed_tasks: List[str] = field(default_factory=list)
    failed_tasks: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "tasks": [t.id for t in self.tasks],
            "dependencies": self.dependencies,
            "timeout_seconds": self.timeout_seconds,
            "status": self.status,
            "completed_tasks": self.completed_tasks,
            "failed_tasks": self.failed_tasks
        }


@dataclass
class ExecutionPlan:
    goal_size: GoalSize
    phases: List[Phase]
    all_tasks: List[Subtask]
    parallel_groups: List[List[str]] = field(default_factory=list)
    total_estimated_duration: int = 0
    is_large_goal: bool = False
    total_tasks: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal_size": self.goal_size.value,
            "phases": [p.to_dict() for p in self.phases],
            "all_tasks": [t.to_dict() for t in self.all_tasks],
            "parallel_groups": self.parallel_groups,
            "total_estimated_duration": self.total_estimated_duration,
            "is_large_goal": self.is_large_goal,
            "total_tasks": self.total_tasks
        }


# Size detection thresholds
TRIVIAL_THRESHOLD = 50
SMALL_THRESHOLD = 150
MEDIUM_THRESHOLD = 300


class PlanningEngine:
    """Generates execution plans from intents and goals."""
    
    def __init__(self, max_phases: int = 6, max_tasks: int = 20):
        self._phase_templates = self._load_phase_templates()
        self.max_phases = max_phases
        self.max_tasks = max_tasks
    
    def _load_phase_templates(self) -> Dict[str, List[str]]:
        return {
            "full_app_build": ["Setup project", "Create models", "Implement API", "Create frontend", "Integrate", "Test"],
            "api_build": ["Design API", "Create routes", "Add logic", "Add tests"],
            "bug_fix": ["Investigate", "Identify", "Fix", "Test"],
            "refactor": ["Analyze", "Plan", "Refactor", "Verify"],
            "default": ["Analyze", "Plan", "Execute", "Verify"]
        }
    
    def detect_goal_size(self, goal: str, intent: Any = None) -> GoalSize:
        goal_len = len(goal)
        word_count = len(goal.split())
        
        # Keywords indicating large goals
        large_keywords = ["platform", "system", "app", "application", "social", "ecommerce", "marketplace", "dashboard"]
        large_indicators = sum(1 for kw in large_keywords if kw in goal.lower())
        
        if large_indicators >= 2 or word_count > 20:
            return GoalSize.PLATFORM
        if large_indicators >= 1 or word_count > 10:
            return GoalSize.LARGE
        if goal_len > MEDIUM_THRESHOLD or word_count > 7:
            return GoalSize.MEDIUM
        if goal_len > SMALL_THRESHOLD or word_count > 4:
            return GoalSize.SMALL
        return GoalSize.TRIVIAL
    
    def generate_plan(self, intent: Any, goal: str, constraints: Optional[Dict] = None) -> Union[ExecutionPlan, Any]:
        """Generate an execution plan. For large goals, delegates to goal_decomposer."""
        goal_size = self.detect_goal_size(goal, intent)
        
        # Check if this is a large/platform goal
        if goal_size in [GoalSize.LARGE, GoalSize.PLATFORM]:
            return self._generate_large_plan(goal, intent, constraints)
        
        # Small goals - use simple planning
        return self._generate_simple_plan(intent, goal, constraints)
    
    def _generate_simple_plan(self, intent: Any, goal: str, constraints: Optional[Dict]) -> ExecutionPlan:
        task_type = getattr(intent, 'task_type', None)
        task_type_str = task_type.value if hasattr(task_type, 'value') else str(task_type) if task_type else "default"
        phases_template = self._phase_templates.get(task_type_str, self._phase_templates["default"])
        
        phase = Phase(
            id=1,
            name="Execution",
            description="Execute all tasks",
            timeout_seconds=1800
        )
        
        subtasks = []
        for i, desc in enumerate(phases_template):
            subtask = self._create_subtask(i, desc, intent)
            subtask.phase_id = 1
            subtasks.append(subtask)
        
        phase.tasks = subtasks
        
        return ExecutionPlan(
            goal_size=GoalSize.TRIVIAL,
            phases=[phase],
            all_tasks=subtasks,
            parallel_groups=[],
            total_estimated_duration=sum(s.estimated_duration for s in subtasks),
            is_large_goal=False,
            total_tasks=len(subtasks)
        )
    
    def _generate_large_plan(self, goal: str, intent: Any, constraints: Optional[Dict]) -> ExecutionPlan:
        try:
            from core.goal_decomposer import goal_decomposer, DecomposedGoal
            decomposed = goal_decomposer.decompose(goal, getattr(intent, 'stack_hints', None) if intent else None)
            
            phases = []
            all_tasks = []
            
            for decomp_phase in decomposed.phases[:self.max_phases]:
                phase = Phase(
                    id=decomp_phase.id,
                    name=decomp_phase.name,
                    description=decomp_phase.description,
                    dependencies=decomp_phase.dependencies,
                    timeout_seconds=decomp_phase.timeout_seconds
                )
                
                for component in decomp_phase.components:
                    for task_data in component.tasks[:5]:
                        subtask = Subtask(
                            id=task_data["id"],
                            description=task_data["description"],
                            phase_id=decomp_phase.id,
                            component_id=component.id,
                            dependencies=component.dependencies,
                            required_capabilities=self._get_capabilities_for_component(component)
                        )
                        phase.tasks.append(subtask)
                        all_tasks.append(subtask)
                
                phases.append(phase)
            
            all_tasks = all_tasks[:self.max_tasks]
            
            return ExecutionPlan(
                goal_size=GoalSize.PLATFORM,
                phases=phases,
                all_tasks=all_tasks,
                parallel_groups=[],
                total_estimated_duration=sum(p.timeout_seconds for p in phases),
                is_large_goal=True,
                total_tasks=len(all_tasks)
            )
            
        except ImportError:
            return self._generate_simple_plan(intent, goal, constraints)
    
    def _create_subtask(self, index: int, description: str, intent: Any) -> Subtask:
        return Subtask(
            id=f"task_{index}_{uuid.uuid4().hex[:4]}",
            description=description,
            target_files=self._get_target_files(description, intent),
            required_capabilities=self._get_capabilities(description),
            parallel_safe=self._is_parallel_safe(description),
            estimated_duration=self._estimate_duration(description)
        )
    
    def _is_parallel_safe(self, description: str) -> bool:
        sequential_keywords = ["integrate", "finalize", "deploy"]
        return not any(k in description.lower() for k in sequential_keywords)
    
    def _get_target_files(self, description: str, intent: Any) -> List[str]:
        files = []
        desc_lower = description.lower()
        stack = getattr(intent, 'stack_hints', []) if intent else []
        
        if "model" in desc_lower: files.extend(["models.py", "database.py"])
        if "api" in desc_lower: files.extend(["routes.py", "main.py"])
        if "frontend" in desc_lower or "ui" in desc_lower: files.extend(["pages/", "components/"])
        if "test" in desc_lower: files.append("tests/")
        
        return list(set(files))
    
    def _get_capabilities(self, description: str) -> List[str]:
        desc_lower = description.lower()
        caps = []
        if any(k in desc_lower for k in ["setup", "create", "implement"]): caps.extend(["AUTONOMOUS_EXECUTION"])
        if "test" in desc_lower: caps.extend(["TESTING"])
        if any(k in desc_lower for k in ["fix", "edit"]): caps.extend(["PRECISION_EDITING"])
        return caps if caps else ["AUTONOMOUS_EXECUTION"]
    
    def _get_capabilities_for_component(self, component) -> List[str]:
        type_map = {
            "authentication": ["AUTONOMOUS_EXECUTION", "SECURITY"],
            "backend_api": ["BACKEND_DEVELOPMENT"],
            "frontend_ui": ["UI_GENERATION", "FRONTEND_DEVELOPMENT"],
            "database": ["DATABASE_DESIGN"],
            "messaging": ["BACKEND_DEVELOPMENT"],
            "notifications": ["BACKEND_DEVELOPMENT"],
            "posts_system": ["BACKEND_DEVELOPMENT", "FRONTEND_DEVELOPMENT"],
            "user_profiles": ["BACKEND_DEVELOPMENT", "FRONTEND_DEVELOPMENT"],
        }
        return type_map.get(component.id, ["AUTONOMOUS_EXECUTION"])
    
    def _estimate_duration(self, description: str) -> int:
        if "integrate" in description.lower(): return 600
        if "test" in description.lower(): return 300
        return 300


planning_engine = PlanningEngine()
