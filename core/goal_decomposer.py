"""
Goal Decomposer - Breaks large goals into structured components and phases
"""
import uuid
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class ComponentType(Enum):
    AUTHENTICATION = "authentication"
    USER_PROFILES = "user_profiles"
    POSTS_SYSTEM = "posts_system"
    MESSAGING = "messaging"
    NOTIFICATIONS = "notifications"
    FRONTEND_UI = "frontend_ui"
    BACKEND_API = "backend_api"
    DATABASE = "database"
    MEDIA = "media"
    SEARCH = "search"
    ADMIN = "admin"
    ANALYTICS = "analytics"
    PAYMENTS = "payments"
    SECURITY = "security"


class PhaseType(Enum):
    ARCHITECTURE = "architecture"
    BACKEND_SCAFFOLD = "backend_scaffold"
    FRONTEND_SCAFFOLD = "frontend_scaffold"
    FEATURE_IMPLEMENTATION = "feature_implementation"
    INTEGRATION = "integration"
    TESTING = "testing"
    DEPLOYMENT = "deployment"


@dataclass
class Component:
    id: str
    name: str
    component_type: ComponentType
    description: str
    dependencies: List[str] = field(default_factory=list)
    estimated_complexity: str = "medium"
    tasks: List[Dict] = field(default_factory=list)


@dataclass
class Phase:
    id: int
    name: str
    phase_type: PhaseType
    description: str
    components: List[Component] = field(default_factory=list)
    dependencies: List[int] = field(default_factory=list)
    timeout_seconds: int = 1800
    status: str = "pending"
    completed_tasks: List[str] = field(default_factory=list)
    failed_tasks: List[str] = field(default_factory=list)


@dataclass
class DecomposedGoal:
    goal: str
    components: List[Component]
    phases: List[Phase]
    total_tasks: int
    estimated_duration_minutes: int
    complexity: str
    recommendations: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "components": [
                {"id": c.id, "name": c.name, "type": c.component_type.value, 
                 "description": c.description, "dependencies": c.dependencies}
                for c in self.components
            ],
            "phases": [
                {"id": p.id, "name": p.name, "type": p.phase_type.value,
                 "description": p.description, "components": [c.id for c in p.components],
                 "dependencies": p.dependencies, "timeout_seconds": p.timeout_seconds}
                for p in self.phases
            ],
            "total_tasks": self.total_tasks,
            "estimated_duration_minutes": self.estimated_duration_minutes,
            "complexity": self.complexity,
            "recommendations": self.recommendations
        }


class GoalDecomposer:
    def __init__(self, max_phases: int = 6, max_tasks_per_component: int = 10, default_phase_timeout: int = 1800):
        self.max_phases = max_phases
        self.max_tasks_per_component = max_tasks_per_component
        self.default_phase_timeout = default_phase_timeout
    
    def decompose(self, goal: str, stack: Optional[str] = None) -> DecomposedGoal:
        goal_lower = goal.lower()
        
        components = []
        
        if any(kw in goal_lower for kw in ["auth", "login", "register", "signup", "password"]):
            components.append(Component(id="auth", name="Authentication", component_type=ComponentType.AUTHENTICATION,
                description="User authentication system", tasks=[
                    {"id": "auth_design", "description": "Design authentication schema"},
                    {"id": "auth_login", "description": "Implement login/logout"},
                    {"id": "auth_register", "description": "Implement registration"},
                    {"id": "auth_tests", "description": "Write authentication tests"},
                ]))
        
        if any(kw in goal_lower for kw in ["user", "profile", "account"]):
            components.append(Component(id="profiles", name="User Profiles", component_type=ComponentType.USER_PROFILES,
                description="User profile management", tasks=[
                    {"id": "profiles_design", "description": "Design profile schema"},
                    {"id": "profiles_api", "description": "Create profile API"},
                    {"id": "profiles_tests", "description": "Write profile tests"},
                ]))
        
        if any(kw in goal_lower for kw in ["post", "content", "article", "feed", "social"]):
            components.append(Component(id="posts", name="Posts System", component_type=ComponentType.POSTS_SYSTEM,
                description="Content posting and feed", tasks=[
                    {"id": "posts_design", "description": "Design posts schema"},
                    {"id": "posts_api", "description": "Create posts API"},
                    {"id": "posts_ui", "description": "Create posts UI"},
                    {"id": "posts_tests", "description": "Write posts tests"},
                ]))
        
        if any(kw in goal_lower for kw in ["message", "chat", "dm", "conversation"]):
            components.append(Component(id="messaging", name="Messaging", component_type=ComponentType.MESSAGING,
                description="Messaging system", tasks=[
                    {"id": "msg_design", "description": "Design messaging schema"},
                    {"id": "msg_api", "description": "Create messaging API"},
                    {"id": "msg_ui", "description": "Create messaging UI"},
                ]))
        
        if any(kw in goal_lower for kw in ["notify", "alert", "email"]):
            components.append(Component(id="notifications", name="Notifications", component_type=ComponentType.NOTIFICATIONS,
                description="Notification system", tasks=[
                    {"id": "notif_design", "description": "Design notification schema"},
                    {"id": "notif_api", "description": "Create notification API"},
                ]))
        
        if any(kw in goal_lower for kw in ["frontend", "ui", "interface", "react", "vue", "angular"]):
            components.append(Component(id="frontend", name="Frontend UI", component_type=ComponentType.FRONTEND_UI,
                description="Frontend user interface", tasks=[
                    {"id": "ui_design", "description": "Design UI components"},
                    {"id": "ui_pages", "description": "Create page layouts"},
                    {"id": "ui_connect", "description": "Connect to API"},
                ]))
        
        if any(kw in goal_lower for kw in ["api", "endpoint", "backend", "server"]):
            components.append(Component(id="api", name="Backend API", component_type=ComponentType.BACKEND_API,
                description="Backend API endpoints", tasks=[
                    {"id": "api_design", "description": "Design API structure"},
                    {"id": "api_crud", "description": "Implement CRUD endpoints"},
                    {"id": "api_tests", "description": "Write API tests"},
                ]))
        
        if any(kw in goal_lower for kw in ["database", "db", "schema", "model", "sql"]):
            components.append(Component(id="database", name="Database", component_type=ComponentType.DATABASE,
                description="Database schema and models", tasks=[
                    {"id": "db_schema", "description": "Design database schema"},
                    {"id": "db_migrations", "description": "Create migrations"},
                ], dependencies=["auth"] if components and components[0].id == "auth" else []))
        
        phases = self._create_phases(components)
        
        return DecomposedGoal(
            goal=goal,
            components=components,
            phases=phases,
            total_tasks=sum(len(c.tasks) for c in components),
            estimated_duration_minutes=len(phases) * 30,
            complexity="high" if len(components) > 4 else "medium",
            recommendations=["Build components with least dependencies first", "Integrate frontend only after APIs are stable"]
        )
    
    def _create_phases(self, components: List[Component]) -> List[Phase]:
        phases = []
        
        phase_defs = [
            ("Architecture & Design", PhaseType.ARCHITECTURE, [c for c in components if c.component_type in [ComponentType.DATABASE, ComponentType.AUTHENTICATION]]),
            ("Backend Scaffolding", PhaseType.BACKEND_SCAFFOLD, [c for c in components if c.component_type == ComponentType.BACKEND_API]),
            ("Frontend Scaffolding", PhaseType.FRONTEND_SCAFFOLD, [c for c in components if c.component_type == ComponentType.FRONTEND_UI]),
            ("Feature Implementation", PhaseType.FEATURE_IMPLEMENTATION, [c for c in components if c.component_type not in [ComponentType.DATABASE, ComponentType.BACKEND_API, ComponentType.FRONTEND_UI]]),
            ("Integration", PhaseType.INTEGRATION, components),
            ("Testing & QA", PhaseType.TESTING, components),
        ]
        
        for i, (name, ptype, comps) in enumerate(phase_defs[:self.max_phases]):
            phases.append(Phase(
                id=i + 1, name=name, phase_type=ptype,
                description=f"{name} phase",
                components=comps,
                dependencies=[i] if i > 0 else [],
                timeout_seconds=self.default_phase_timeout
            ))
        
        return phases


goal_decomposer = GoalDecomposer()
