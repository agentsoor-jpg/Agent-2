"""
Template Matcher - Matches user goals to internal templates
"""
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class TemplateMatch:
    template_id: str
    template_name: str
    match_score: float
    matching_features: List[str]
    missing_features: List[str]
    adaptation_required: bool


TEMPLATE_REGISTRY = {
    "fastapi_crud": {
        "name": "FastAPI CRUD Starter",
        "features": ["auth", "crud", "api", "database"],
        "stack": ["python", "fastapi", "sqlalchemy"],
        "ideal_for": ["api", "backend", "rest", "crud"]
    },
    "social_media": {
        "name": "Social Media Backend",
        "features": ["auth", "posts", "feed", "comments", "likes", "profiles"],
        "stack": ["python", "fastapi", "redis", "postgresql"],
        "ideal_for": ["social", "posts", "feed", "facebook-like", "twitter-like"]
    },
    "nextjs_dashboard": {
        "name": "Next.js Dashboard",
        "features": ["dashboard", "admin", "charts", "tables"],
        "stack": ["typescript", "nextjs", "tailwind"],
        "ideal_for": ["dashboard", "admin", "analytics", "cms"]
    },
    "ecommerce": {
        "name": "E-commerce API",
        "features": ["auth", "products", "cart", "checkout", "orders", "payments"],
        "stack": ["python", "fastapi", "stripe", "postgresql"],
        "ideal_for": ["ecommerce", "shop", "store", "marketplace", "cart"]
    },
    "saas_starter": {
        "name": "SaaS Starter",
        "features": ["auth", "billing", "teams", "workspace"],
        "stack": ["typescript", "nextjs", "prisma", "stripe"],
        "ideal_for": ["saas", "subscription", "multi-tenant", "dashboard"]
    }
}


class TemplateMatcher:
    MAX_CANDIDATES = 10
    
    def __init__(self):
        self._templates = TEMPLATE_REGISTRY
        self._match_cache = {}
    
    def match(self, goal: str, stack: List[str] = None, max_results: int = 5) -> List[TemplateMatch]:
        goal_lower = goal.lower()
        results = []
        
        for template_id, template in self._templates.items():
            matching_features = []
            missing_features = []
            match_score = 0.0
            
            for keyword in template.get("ideal_for", []):
                if keyword in goal_lower:
                    match_score += 0.3
                    matching_features.append(keyword)
            
            for feature in template.get("features", []):
                if feature in goal_lower:
                    match_score += 0.1
                    matching_features.append(feature)
                else:
                    missing_features.append(feature)
            
            if stack:
                template_stack = [s.lower() for s in template.get("stack", [])]
                stack_matches = sum(1 for s in stack if s.lower() in template_stack)
                if stack_matches > 0:
                    match_score += (stack_matches / len(stack)) * 0.2
            
            match_score = min(match_score, 1.0)
            
            if match_score > 0.2:
                results.append(TemplateMatch(
                    template_id=template_id,
                    template_name=template["name"],
                    match_score=match_score,
                    matching_features=matching_features,
                    missing_features=missing_features,
                    adaptation_required=len(missing_features) > 0
                ))
        
        results.sort(key=lambda x: x.match_score, reverse=True)
        return results[:min(max_results, self.MAX_CANDIDATES)]
    
    def get_best_match(self, goal: str, stack: List[str] = None) -> Optional[TemplateMatch]:
        matches = self.match(goal, stack, max_results=1)
        return matches[0] if matches else None


template_matcher = TemplateMatcher()
