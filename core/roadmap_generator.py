"""
Roadmap Generator - Generates full project roadmaps from high-level goals
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


@dataclass
class ProductFeature:
    id: str
    name: str
    description: str
    priority: str
    category: str
    dependencies: List[str] = field(default_factory=list)
    estimated_effort: str = "medium"


@dataclass
class SystemComponent:
    id: str
    name: str
    type: str
    description: str
    features: List[str] = field(default_factory=list)
    technology: str = "default"
    agent_owner: str = "openhands"


@dataclass
class Milestone:
    id: str
    name: str
    description: str
    features: List[str] = field(default_factory=list)
    weeks: int = 2


@dataclass
class Roadmap:
    goal: str
    complexity: str
    product_breakdown: List[ProductFeature]
    system_components: List[SystemComponent]
    milestones: List[Milestone]
    development_phases: List[Dict]
    recommended_stack: List[str]
    estimated_months: int
    architecture_type: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "complexity": self.complexity,
            "product_breakdown": [vars(f) if hasattr(f, "__dict__") else f for f in self.product_breakdown],
            "system_components": [vars(c) if hasattr(c, "__dict__") else c for c in self.system_components],
            "milestones": [vars(m) if hasattr(m, "__dict__") else m for m in self.milestones],
            "development_phases": self.development_phases,
            "recommended_stack": self.recommended_stack,
            "estimated_months": self.estimated_months,
            "architecture_type": self.architecture_type
        }
    
    def to_markdown(self) -> str:
        md = f"# Project Roadmap: {self.goal}\n\n"
        md += f"**Complexity:** {self.complexity}\n"
        md += f"**Estimated Duration:** {self.estimated_months} months\n"
        md += f"**Architecture:** {self.architecture_type}\n\n"
        md += "## Recommended Stack\n"
        md += ", ".join(self.recommended_stack) + "\n\n"
        md += "## System Components\n"
        for comp in self.system_components:
            md += f"### {comp.name} ({comp.type})\n{comp.description}\n- Owner: {comp.agent_owner}\n\n"
        md += "## Development Phases\n"
        for i, phase in enumerate(self.development_phases):
            md += f"### Phase {i+1}: {phase.get('name', 'Phase')}\n{phase.get('description', '')}\nWeeks: {phase.get('weeks', 2)}\n\n"
        return md


class RoadmapGenerator:
    def __init__(self):
        self._platform_templates = self._load_templates()
    
    def _load_templates(self) -> Dict:
        return {
            "social_media": {
                "components": [
                    {"id": "auth", "name": "Authentication Service", "type": "service",
                     "description": "User registration, login, OAuth", "features": ["signup", "login", "oauth"],
                     "technology": "JWT + OAuth2", "agent_owner": "openhands"},
                    {"id": "profiles", "name": "User Profiles Service", "type": "service",
                     "description": "User profiles, avatars", "features": ["profile_view", "profile_edit"],
                     "technology": "FastAPI + PostgreSQL", "agent_owner": "aider"},
                    {"id": "posts", "name": "Posts Service", "type": "service",
                     "description": "Create, edit, delete posts", "features": ["create_post", "like_post", "comment"],
                     "technology": "FastAPI + Redis", "agent_owner": "openhands"},
                    {"id": "messaging", "name": "Messaging Service", "type": "service",
                     "description": "Direct messages, group chats", "features": ["send_message", "group_chat"],
                     "technology": "WebSocket + Redis", "agent_owner": "openhands"},
                    {"id": "notifications", "name": "Notifications Service", "type": "service",
                     "description": "Push notifications, email alerts", "features": ["push_notification", "email_alert"],
                     "technology": "Firebase + SendGrid", "agent_owner": "bolt"},
                    {"id": "frontend", "name": "Frontend Application", "type": "frontend",
                     "description": "Next.js single-page application", "features": ["home_feed", "profile_page"],
                     "technology": "Next.js + Tailwind", "agent_owner": "bolt"},
                    {"id": "api_gateway", "name": "API Gateway", "type": "infrastructure",
                     "description": "Route requests to services", "features": ["routing", "rate_limiting"],
                     "technology": "Nginx", "agent_owner": "openhands"},
                    {"id": "database", "name": "Database Layer", "type": "database",
                     "description": "PostgreSQL + Redis", "features": ["users_table", "posts_table"],
                     "technology": "PostgreSQL + Redis", "agent_owner": "openhands"},
                ],
                "phases": [
                    {"Name": "Foundation", "description": "Setup project, auth, database", "weeks": 3},
                    {"Name": "Core Features", "description": "Profiles, posts, feed", "weeks": 4},
                    {"Name": "Social Features", "description": "Messaging, notifications", "weeks": 4},
                    {"Name": "Polish", "description": "Frontend polish, testing", "weeks": 3},
                    {"Name": "Launch Prep", "description": "DevOps, deployment", "weeks": 2},
                ],
                "milestones": [
                    {"id": "mvp", "name": "MVP", "description": "Auth + Profiles + Basic Posts", "weeks": 5},
                    {"id": "beta", "name": "Beta", "description": "Full social features", "weeks": 8},
                    {"id": "launch", "name": "Launch", "description": "Production-ready platform", "weeks": 12},
                ],
                "stack": ["Next.js", "FastAPI", "PostgreSQL", "Redis", "Docker"],
                "months": 3
            },
        }
    
    def generate(self, goal: str, stack: Optional[List[str]] = None) -> Roadmap:
        goal_lower = goal.lower()
        complexity = self._detect_complexity(goal_lower)
        template_key = self._detect_platform_type(goal_lower)
        template = self._platform_templates.get(template_key, self._platform_templates["social_media"])
        components = [SystemComponent(**c) for c in template["components"]]
        features = self._extract_features(components)
        milestones = [Milestone(**m) for m in template["milestones"]]
        return Roadmap(
            goal=goal, complexity=complexity, product_breakdown=features,
            system_components=components, milestones=milestones,
            development_phases=template["phases"],
            recommended_stack=stack or template["stack"],
            estimated_months=template["months"],
            architecture_type="Microservices"
        )
    
    def _detect_complexity(self, goal: str) -> str:
        if any(w in goal for w in ["enterprise", "large scale"]): return "enterprise"
        if any(w in goal for w in ["platform", "social", "marketplace"]): return "complex"
        if any(w in goal for w in ["app", "system", "full"]): return "moderate"
        return "simple"
    
    def _detect_platform_type(self, goal: str) -> str:
        if any(w in goal for w in ["social", "facebook", "twitter", "posts", "feed"]): return "social_media"
        return "social_media"
    
    def _extract_features(self, components: List[SystemComponent]) -> List[ProductFeature]:
        features = []
        feature_id = 1
        for comp in components:
            for feat_name in comp.features:
                features.append(ProductFeature(
                    id=f"feat_{feature_id}", name=feat_name.replace("_", " ").title(),
                    description=f"{feat_name} for {comp.name}",
                    priority="high" if feat_name in ["signup", "login"] else "medium",
                    category=comp.type, estimated_effort="small" if feat_name in ["login"] else "medium"
                ))
                feature_id += 1
        return features


roadmap_generator = RoadmapGenerator()
