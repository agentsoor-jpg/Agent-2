"""
Assumption Manager - Generates and tracks safe default assumptions
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Assumption:
    key: str
    value: str
    source: str
    reason: str
    confirmed: bool = False
    auto_assumed: bool = False
    timestamp: float = field(default_factory=datetime.now().timestamp)


class AssumptionManager:
    def __init__(self):
        self._assumptions: Dict[str, List[Assumption]] = {}
    
    def generate_defaults(self, goal: str, ambiguities: List[Any]) -> List[Assumption]:
        goal_lower = goal.lower()
        assumptions = []
        
        # Scope assumption
        if "platform" in goal_lower or "system" in goal_lower:
            assumptions.append(Assumption(
                key="product_scope",
                value="mvp_platform",
                source="system",
                reason="Broad scope - defaulting to MVP",
                auto_assumed=True
            ))
        
        # Platform assumption
        if "mobile" not in goal_lower and "ios" not in goal_lower and "android" not in goal_lower:
            assumptions.append(Assumption(
                key="platform",
                value="web_first",
                source="system",
                reason="No mobile specified - web-first approach",
                auto_assumed=True
            ))
        
        # Features assumption based on type
        if any(w in goal_lower for w in ["social", "facebook", "posts", "feed", "twitter"]):
            assumptions.append(Assumption(
                key="phase_1_features",
                value=["auth", "profiles", "posts", "feed", "comments", "notifications"],
                source="system",
                reason="Core social features for platform-like request"
            ))
        elif any(w in goal_lower for w in ["ecommerce", "shop", "store", "cart"]):
            assumptions.append(Assumption(
                key="phase_1_features",
                value=["auth", "products", "cart", "checkout", "orders"],
                source="system",
                reason="Core e-commerce features"
            ))
        elif any(w in goal_lower for w in ["saas", "subscription", "dashboard"]):
            assumptions.append(Assumption(
                key="phase_1_features",
                value=["auth", "workspace", "billing", "core_feature"],
                source="system",
                reason="Core SaaS features"
            ))
        else:
            assumptions.append(Assumption(
                key="phase_1_features",
                value=["auth", "basic_crud"],
                source="system",
                reason="Minimal MVP features"
            ))
        
        # Stack assumption
        assumptions.append(Assumption(
            key="tech_stack",
            value={"frontend": "Next.js", "backend": "FastAPI", "database": "PostgreSQL"},
            source="system",
            reason="Modern full-stack defaults",
            auto_assumed=True
        ))
        
        # Scale assumption
        assumptions.append(Assumption(
            key="scale",
            value="startup_scale",
            source="system",
            reason="Scalable but not enterprise from day one",
            auto_assumed=True
        ))
        
        return assumptions
    
    def store_assumptions(self, workflow_id: str, assumptions: List[Assumption]):
        self._assumptions[workflow_id] = assumptions
    
    def get_assumptions(self, workflow_id: str) -> List[Assumption]:
        return self._assumptions.get(workflow_id, [])
    
    def to_dict_list(self, assumptions: List[Assumption]) -> List[Dict]:
        return [
            {"key": a.key, "value": a.value, "source": a.source, "reason": a.reason, "confirmed": a.confirmed, "auto_assumed": a.auto_assumed}
            for a in assumptions
        ]


assumption_manager = AssumptionManager()
