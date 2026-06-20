"""
Repo Search Engine - Searches for candidate repositories/templates
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass


@dataclass
class Candidate:
    name: str
    source_type: str
    url: Optional[str]
    stack: List[str]
    purpose: str
    score_hint: float
    internal: bool = False


INTERNAL_TEMPLATES = [
    {"name": "FastAPI CRUD Starter", "stack": ["python", "fastapi", "postgresql"], "purpose": "REST API with CRUD operations", "score_hint": 0.7},
    {"name": "Next.js Dashboard", "stack": ["typescript", "nextjs", "react"], "purpose": "Admin dashboard template", "score_hint": 0.6},
    {"name": "Social Media Backend", "stack": ["python", "fastapi", "redis", "postgresql"], "purpose": "Social media API with posts/feed", "score_hint": 0.8},
    {"name": "E-commerce API", "stack": ["python", "fastapi", "stripe"], "purpose": "E-commerce with payments", "score_hint": 0.75},
    {"name": "SaaS Starter", "stack": ["typescript", "nextjs", "prisma"], "purpose": "Multi-tenant SaaS application", "score_hint": 0.7},
]


class RepoSearchEngine:
    MAX_CANDIDATES = 10
    DEFAULT_RETURN = 5
    
    def __init__(self):
        self._internal_templates = INTERNAL_TEMPLATES
        self._cache = {}
    
    def search(self, goal: str, stack: List[str] = None, repo_url: str = None, max_results: int = None) -> Dict:
        max_results = min(max_results or self.DEFAULT_RETURN, self.MAX_CANDIDATES)
        goal_lower = goal.lower()
        
        candidates = []
        
        if repo_url:
            candidates.append({
                "name": repo_url.split("/")[-1].replace(".git", ""),
                "source_type": "github_repo",
                "url": repo_url,
                "stack": stack or [],
                "purpose": "User-provided repository",
                "score_hint": 1.0
            })
        
        for template in self._internal_templates:
            score = self._calculate_match(goal_lower, template, stack)
            if score > 0.3:
                candidates.append({
                    "name": template["name"],
                    "source_type": "internal_template",
                    "url": None,
                    "stack": template["stack"],
                    "purpose": template["purpose"],
                    "score_hint": round(score, 2)
                })
        
        candidates.sort(key=lambda x: x["score_hint"], reverse=True)
        candidates = candidates[:max_results]
        
        return {
            "candidates": candidates,
            "total_found": len(candidates)
        }
    
    def _calculate_match(self, goal: str, template: Dict, stack: List[str] = None) -> float:
        score = 0.0
        template_stack = template.get("stack", [])
        template_purpose = template.get("purpose", "").lower()
        
        if stack:
            stack_matches = sum(1 for s in stack if s.lower() in [t.lower() for t in template_stack])
            score += (stack_matches / len(stack)) * 0.4
        
        goal_keywords = ["social", "api", "crud", "dashboard", "saas", "ecommerce", "posts", "feed", "admin", "blog"]
        for keyword in goal_keywords:
            if keyword in goal and keyword in template_purpose:
                score += 0.15
        
        if "social" in goal and "social" in template_purpose:
            score += 0.3
        if "dashboard" in goal and "dashboard" in template_purpose:
            score += 0.3
        if "api" in goal and "api" in template_purpose:
            score += 0.2
        
        return min(score, 1.0)


repo_search_engine = RepoSearchEngine()
