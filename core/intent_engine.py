"""
Intent Engine - Analyzes and classifies user goals
"""
import re
from enum import Enum
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


class TaskType(Enum):
    FULL_APP_BUILD = "full_app_build"
    API_BUILD = "api_build"
    FRONTEND_BUILD = "frontend_build"
    BACKEND_BUILD = "backend_build"
    BUG_FIX = "bug_fix"
    REFACTOR = "refactor"
    REVIEW = "review"
    DEPLOYMENT = "deployment"
    DEBUGGING = "debugging"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    CONFIGURATION = "configuration"
    UNKNOWN = "unknown"


class Complexity(Enum):
    TRIVIAL = "trivial"
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"
    EXPERT = "expert"


@dataclass
class Intent:
    task_type: TaskType
    complexity: Complexity
    stack_hints: List[str] = field(default_factory=list)
    required_capabilities: List[str] = field(default_factory=list)
    estimated_strategy: str = ""
    raw_goal: str = ""
    keywords: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_type": self.task_type.value,
            "complexity": self.complexity.value,
            "stack_hints": self.stack_hints,
            "required_capabilities": self.required_capabilities,
            "estimated_strategy": self.estimated_strategy,
            "keywords": self.keywords
        }


TASK_PATTERNS = {
    TaskType.FULL_APP_BUILD: [r"build.*app", r"create.*app", r"new.*project", r"full.*stack"],
    TaskType.API_BUILD: [r"build.*api", r"create.*api", r"rest.*api", r"graphql.*api"],
    TaskType.FRONTEND_BUILD: [r"build.*frontend", r"create.*ui", r"dashboard", r"react.*app"],
    TaskType.BUG_FIX: [r"fix.*bug", r"bug.*fix", r"fix.*error", r"fix.*issue"],
    TaskType.REFACTOR: [r"refactor", r"restructure", r"improve.*code", r"clean.*code"],
    TaskType.REVIEW: [r"review.*code", r"code.*review", r"audit"],
    TaskType.DEPLOYMENT: [r"deploy", r"deployment", r"dockerize", r"ci/cd"],
    TaskType.DEBUGGING: [r"debug", r"debugging", r"investigate", r"diagnose"],
}

STACK_PATTERNS = {
    "python": [r"python", r"django", r"flask", r"fastapi"],
    "javascript": [r"javascript", r"node\.js", r"express"],
    "typescript": [r"typescript", r"ts"],
    "react": [r"react", r"next\.js", r"nextjs"],
    "database": [r"postgresql", r"mysql", r"mongodb", r"redis"],
    "docker": [r"docker", r"container", r"kubernetes"],
}


class IntentEngine:
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        self._compiled_task_patterns = {k: [re.compile(p, re.I) for p in v] for k, v in TASK_PATTERNS.items()}
        self._compiled_stack_patterns = {k: [re.compile(p, re.I) for p in v] for k, v in STACK_PATTERNS.items()}
    
    def analyze(self, goal: str, stack: Optional[str] = None) -> Intent:
        goal_lower = goal.lower()
        words = self._extract_keywords(goal)
        task_type = self._classify_task_type(goal_lower)
        complexity = self._determine_complexity(goal_lower)
        stack_hints = self._extract_stack_hints(goal_lower, stack)
        capabilities = self._determine_capabilities(task_type, stack_hints)
        strategy = self._determine_strategy(task_type, complexity)
        
        return Intent(task_type=task_type, complexity=complexity, stack_hints=stack_hints,
                      required_capabilities=capabilities, estimated_strategy=strategy,
                      raw_goal=goal, keywords=words)
    
    def _extract_keywords(self, text: str) -> List[str]:
        stop_words = {"a", "an", "the", "is", "are", "was", "be", "have", "has", "do", "does", 
                      "did", "will", "would", "could", "should", "can", "need", "to", "of", "in",
                      "for", "on", "with", "at", "by", "from", "as", "it", "i", "we", "you"}
        words = re.findall(r'\b[a-zA-Z]{2,}\b', text.lower())
        return [w for w in words if w not in stop_words]
    
    def _classify_task_type(self, goal_lower: str) -> TaskType:
        scores = {}
        for task_type, patterns in self._compiled_task_patterns.items():
            score = sum(1 for p in patterns if p.search(goal_lower))
            if score > 0:
                scores[task_type] = score
        return max(scores, key=scores.get) if scores else TaskType.UNKNOWN
    
    def _determine_complexity(self, goal_lower: str) -> Complexity:
        score = 3
        for w in ["complex", "multiple", "enterprise", "distributed", "architecture"]:
            if w in goal_lower: score += 1
        for w in ["simple", "basic", "small", "quick", "easy"]:
            if w in goal_lower: score -= 1
        return [Complexity.TRIVIAL, Complexity.SIMPLE, Complexity.MEDIUM, Complexity.COMPLEX, Complexity.EXPERT][max(0, min(4, score - 1))]
    
    def _extract_stack_hints(self, goal_lower: str, explicit_stack: Optional[str]) -> List[str]:
        hints = []
        if explicit_stack:
            hints.extend([s.strip().lower() for s in explicit_stack.split()])
        for stack, patterns in self._compiled_stack_patterns.items():
            if any(p.search(goal_lower) for p in patterns) and stack not in hints:
                hints.append(stack)
        return hints
    
    def _determine_capabilities(self, task_type: TaskType, stack_hints: List[str]) -> List[str]:
        cap_map = {
            TaskType.FULL_APP_BUILD: ["AUTONOMOUS_EXECUTION", "CODE_GENERATION", "ARCHITECTURE"],
            TaskType.API_BUILD: ["BACKEND_DEVELOPMENT", "DATABASE_DESIGN"],
            TaskType.FRONTEND_BUILD: ["UI_GENERATION", "FRONTEND_DEVELOPMENT"],
            TaskType.BUG_FIX: ["DEBUGGING", "PRECISION_EDITING"],
            TaskType.REFACTOR: ["CODE_ANALYSIS", "REFACTORING"],
            TaskType.REVIEW: ["CODE_REVIEW", "ANALYSIS"],
            TaskType.DEPLOYMENT: ["DEPLOYMENT", "INFRASTRUCTURE"],
            TaskType.DEBUGGING: ["DEBUGGING", "DIAGNOSIS"],
            TaskType.UNKNOWN: ["AUTONOMOUS_EXECUTION"]
        }
        caps = cap_map.get(task_type, cap_map[TaskType.UNKNOWN])
        if "database" in stack_hints: caps.append("DATABASE_WORK")
        if "python" in stack_hints: caps.append("PYTHON")
        return list(set(caps))
    
    def _determine_strategy(self, task_type: TaskType, complexity: Complexity) -> str:
        if complexity == Complexity.TRIVIAL: return "single_agent_fast"
        if complexity == Complexity.SIMPLE: return "single_agent_fast"
        if complexity == Complexity.MEDIUM: return "sequential_phases"
        return "multi_agent_coordinated"


intent_engine = IntentEngine()
