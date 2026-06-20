"""
Planning Engine - Converts user goals into ordered execution steps
"""
import uuid
from typing import Dict, List, Optional, Any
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


class TaskPriority(Enum):
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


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
            "assigned_agent": self.assigned_agent
        }


@dataclass
class ExecutionPlan:
    phases: List[int]
    subtasks: List[Subtask]
    parallel_groups: List[List[str]] = field(default_factory=list)
    total_estimated_duration: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "phases": self.phases,
            "subtasks": [s.to_dict() for s in self.subtasks],
            "parallel_groups": self.parallel_groups,
            "total_estimated_duration": self.total_estimated_duration
        }


class PlanningEngine:
    """Generates execution plans from intents and goals."""
    
    def __init__(self):
        self._phase_templates = self._load_phase_templates()
    
    def _load_phase_templates(self) -> Dict[str, List[str]]:
        return {
            "full_app_build": [
                "Setup project structure",
                "Create database models",
                "Implement API endpoints",
                "Create frontend components",
                "Integrate frontend with API",
                "Add tests and documentation"
            ],
            "api_build": [
                "Define API specification",
                "Create route handlers",
                "Implement business logic",
                "Add database operations",
                "Write API tests"
            ],
            "frontend_build": [
                "Setup frontend framework",
                "Create component structure",
                "Implement UI components",
                "Connect to API",
                "Add styling and polish"
            ],
            "bug_fix": [
                "Investigate and reproduce",
                "Identify root cause",
                "Implement fix",
                "Test the fix"
            ],
            "refactor": [
                "Analyze code structure",
                "Plan refactoring steps",
                "Execute refactoring",
                "Verify functionality"
            ],
            "review": [
                "Gather context",
                "Analyze code",
                "Generate review report"
            ],
            "deployment": [
                "Prepare deployment",
                "Build artifacts",
                "Deploy to target",
                "Verify deployment"
            ],
            "debugging": [
                "Reproduce issue",
                "Collect diagnostics",
                "Identify root cause",
                "Test solution"
            ],
            "default": [
                "Analyze requirements",
                "Plan implementation",
                "Execute task",
                "Verify results"
            ]
        }
    
    def generate_plan(self, intent: Any, goal: str, constraints: Optional[Dict] = None) -> ExecutionPlan:
        """Generate an execution plan from intent and goal."""
        task_type = intent.task_type.value if hasattr(intent.task_type, 'value') else str(intent.task_type)
        phases = self._phase_templates.get(task_type, self._phase_templates["default"])
        
        subtasks = []
        subtask_id_map = {}
        
        for i, phase_desc in enumerate(phases):
            phase_num = i + 1
            subtask = self._create_subtask(
                phase_num=phase_num,
                description=phase_desc,
                intent=intent,
                all_phases=phases
            )
            subtasks.append(subtask)
            subtask_id_map[phase_num] = subtask.id
        
        # Set up dependencies (sequential by default)
        for i, subtask in enumerate(subtasks):
            if i > 0:
                subtask.dependencies = [subtasks[i-1].id]
        
        # Create parallel groups for independent tasks
        parallel_groups = self._identify_parallel_groups(subtasks)
        
        # Calculate total duration
        total_duration = sum(s.estimated_duration for s in subtasks)
        
        return ExecutionPlan(
            phases=list(range(1, len(phases) + 1)),
            subtasks=subtasks,
            parallel_groups=parallel_groups,
            total_estimated_duration=total_duration
        )
    
    def _create_subtask(self, phase_num: int, description: str, intent: Any, all_phases: List[str]) -> Subtask:
        """Create a subtask for a phase."""
        parallel_safe = self._is_parallel_safe(description)
        
        return Subtask(
            id=str(uuid.uuid4())[:8],
            description=description,
            target_files=self._get_target_files(description, intent),
            dependencies=[],
            required_capabilities=self._get_capabilities(description),
            status=TaskStatus.PENDING,
            priority=TaskPriority.NORMAL,
            parallel_safe=parallel_safe,
            estimated_duration=self._estimate_duration(description)
        )
    
    def _is_parallel_safe(self, description: str) -> bool:
        """Determine if this phase can run in parallel with others."""
        parallel_keywords = ["setup", "config", "structure", "analyze", "review", "test"]
        sequential_keywords = ["integrate", "finalize", "deploy", "verify"]
        
        desc_lower = description.lower()
        if any(k in desc_lower for k in sequential_keywords):
            return False
        return any(k in desc_lower for k in parallel_keywords)
    
    def _get_target_files(self, description: str, intent: Any) -> List[str]:
        """Determine target files based on phase description."""
        files = []
        desc_lower = description.lower()
        stack = getattr(intent, 'stack_hints', [])
        
        if "database" in desc_lower or "model" in desc_lower:
            files.extend(["models.py", "database.py", "schemas.py"])
        if "api" in desc_lower or "endpoint" in desc_lower or "route" in desc_lower:
            files.extend(["routes.py", "main.py"])
        if "frontend" in desc_lower or "component" in desc_lower or "ui" in desc_lower:
            files.extend(["pages/", "components/"])
        if "test" in desc_lower:
            files.extend(["tests/", "test_*.py"])
        if "structure" in desc_lower or "setup" in desc_lower:
            if "python" in stack:
                files.extend(["requirements.txt", "setup.py"])
            if "javascript" in stack or "react" in stack:
                files.extend(["package.json", "src/"])
        
        return list(set(files)) if files else []
    
    def _get_capabilities(self, description: str) -> List[str]:
        """Determine required capabilities for this phase."""
        desc_lower = description.lower()
        caps = []
        
        if any(w in desc_lower for w in ["setup", "structure", "create", "implement"]):
            caps.extend(["AUTONOMOUS_EXECUTION", "CODE_GENERATION"])
        if any(w in desc_lower for w in ["test", "verify"]):
            caps.extend(["TESTING", "VERIFICATION"])
        if any(w in desc_lower for w in ["fix", "edit", "modify"]):
            caps.extend(["PRECISION_EDITING", "DEBUGGING"])
        if "deploy" in desc_lower:
            caps.extend(["DEPLOYMENT", "INFRASTRUCTURE"])
        
        return caps if caps else ["AUTONOMOUS_EXECUTION"]
    
    def _estimate_duration(self, description: str) -> int:
        """Estimate duration in seconds based on phase."""
        desc_lower = description.lower()
        
        if "integrate" in desc_lower or "finalize" in desc_lower:
            return 600
        if "test" in desc_lower or "verify" in desc_lower:
            return 300
        if "deploy" in desc_lower:
            return 450
        if any(w in desc_lower for w in ["setup", "config"]):
            return 180
        if "analyze" in desc_lower or "review" in desc_lower:
            return 300
        
        return 300  # default 5 minutes
    
    def _identify_parallel_groups(self, subtasks: List[Subtask]) -> List[List[str]]:
        """Identify which subtasks can run in parallel."""
        groups = []
        current_group = []
        
        for subtask in subtasks:
            if subtask.parallel_safe and not subtask.dependencies:
                current_group.append(subtask.id)
            else:
                if current_group:
                    groups.append(current_group)
                    current_group = []
        
        if current_group:
            groups.append(current_group)
        
        return groups


planning_engine = PlanningEngine()
