"""
Adaptation Engine - Adapts imported code to user requirements
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass


@dataclass
class AdaptationPlan:
    reused_modules: List[str]
    generated_modules: List[str]
    modified_modules: List[str]
    modules_to_remove: List[str]
    adaptation_steps: List[str]


class AdaptationEngine:
    def __init__(self):
        self._adaptation_cache = {}
    
    def create_plan(self, imported_repo: Dict, user_goal: str, stack: List[str] = None) -> AdaptationPlan:
        goal_lower = user_goal.lower()
        imported_features = imported_repo.get("features", imported_repo.get("stack", []))
        
        reused = []
        generated = []
        modified = []
        to_remove = []
        steps = []
        
        for feature in imported_features:
            if feature in goal_lower or self._feature_relevant(feature, goal_lower):
                reused.append(feature)
            else:
                to_remove.append(feature)
        
        goal_features = self._extract_goal_features(goal_lower)
        for gf in goal_features:
            if gf not in reused:
                generated.append(gf)
        
        if reused:
            steps.append(f"Keep existing modules: {', '.join(reused)}")
        if to_remove:
            steps.append(f"Remove unnecessary modules: {', '.join(to_remove)}")
        if generated:
            steps.append(f"Generate new modules: {', '.join(generated)}")
        
        steps.append("Run quality checks on adapted code")
        steps.append("Verify dependencies are satisfied")
        
        return AdaptationPlan(
            reused_modules=reused,
            generated_modules=generated,
            modified_modules=modified,
            modules_to_remove=to_remove,
            adaptation_steps=steps
        )
    
    def _feature_relevant(self, feature: str, goal: str) -> bool:
        relevance_map = {
            "auth": ["auth", "login", "signup", "user"],
            "posts": ["posts", "content", "article", "social"],
            "feed": ["feed", "timeline", "stream"],
            "profiles": ["profile", "user"],
            "dashboard": ["dashboard", "admin", "analytics"],
            "cart": ["cart", "shop", "ecommerce"],
            "payments": ["payment", "checkout", "stripe"],
        }
        
        relevant_terms = relevance_map.get(feature, [feature])
        return any(term in goal for term in relevant_terms)
    
    def _extract_goal_features(self, goal: str) -> List[str]:
        features = []
        
        feature_keywords = {
            "social": ["social", "posts", "feed", "timeline"],
            "messaging": ["message", "chat", "dm"],
            "notifications": ["notification", "alert", "push"],
            "payments": ["payment", "checkout", "stripe"],
            "search": ["search", "find"],
            "media": ["upload", "media", "image", "file"],
        }
        
        for feature, keywords in feature_keywords.items():
            if any(kw in goal for kw in keywords):
                features.append(feature)
        
        return features if features else ["main_service"]


adaptation_engine = AdaptationEngine()
