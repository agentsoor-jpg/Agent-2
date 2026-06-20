"""
Clarification Engine - Detects ambiguity and generates clarification questions
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class ClarificationMode(Enum):
    STRICT = "strict"
    BALANCED = "balanced"
    AUTO_ASSUME = "auto_assume"
    BLUEPRINT_ONLY = "blueprint_only"


@dataclass
class Ambiguity:
    category: str
    description: str
    severity: str
    question: Optional[str] = None


@dataclass
class ClarificationResult:
    needs_clarification: bool
    ambiguities: List[Ambiguity]
    questions: List[str]
    proposed_assumptions: List[Dict]
    fallback_available: bool
    resolution_reason: str = ""


class AmbiguityPatterns:
    SCOPE_BROAD = ["platform", "system", "app", "business", "product"]
    PLATFORM_MISSING = ["build", "create", "make", "develop"]
    FEATURE_MISSING = ["like", "similar", "compare", "like uber", "like facebook", "like twitter"]
    USER_MISSING = ["for users", "for customers", "for business"]
    STACK_MISSING = ["modern", "good", "best", "scalable"]
    MVP_UNCLEAR = ["full", "complete", "whole", "entire"]


class ClarificationEngine:
    def __init__(self):
        self._ambiguity_patterns = AmbiguityPatterns()
    
    def analyze(self, goal: str, mode: ClarificationMode = ClarificationMode.BALANCED) -> ClarificationResult:
        goal_lower = goal.lower()
        ambiguities = []
        questions = []
        proposed_assumptions = []
        
        # Check scope ambiguity
        if any(p in goal_lower for p in self._ambiguity_patterns.SCOPE_BROAD):
            ambiguities.append(Ambiguity(
                category="scope",
                description="Goal mentions broad scope without specific boundaries",
                severity="high",
                question="Should we build an MVP first or go for a full-scale platform?"
            ))
        
        # Check platform ambiguity
        if any(p in goal_lower for p in self._ambiguity_patterns.PLATFORM_MISSING):
            web_indicators = ["web", "website", "frontend", "ui"]
            mobile_indicators = ["mobile", "ios", "android", "app"]
            if not any(w in goal_lower for w in web_indicators + mobile_indicators):
                ambiguities.append(Ambiguity(
                    category="platform",
                    description="Platform type not specified",
                    severity="high",
                    question="Should this be web-only, mobile, or both?"
                ))
        
        # Check feature ambiguity
        if any(p in goal_lower for p in self._ambiguity_patterns.FEATURE_MISSING):
            ambiguities.append(Ambiguity(
                category="features",
                description="Reference to other products without feature list",
                severity="medium",
                question="Which core features are most important to you?"
            ))
        
        # Check MVP vs full ambiguity
        if any(p in goal_lower for p in self._ambiguity_patterns.MVP_UNCLEAR):
            ambiguities.append(Ambiguity(
                category="scope_mvp",
                description="MVP scope unclear",
                severity="medium",
                question="Should we start with MVP (essential features only) or include everything?"
            ))
        
        # Check stack ambiguity
        if not any(s in goal_lower for s in ["python", "javascript", "react", "fastapi", "node", "django", "typescript"]):
            ambiguities.append(Ambiguity(
                category="stack",
                description="Technology stack not specified",
                severity="low",
                question="Do you have a preferred technology stack?"
            ))
        
        # Generate questions and assumptions based on ambiguities
        needs_clarification = len([a for a in ambiguities if a.severity == "high"]) > 0
        
        for ambiguity in ambiguities:
            if ambiguity.question and ambiguity.severity in ["high", "medium"]:
                questions.append(ambiguity.question)
            proposed_assumptions.append({
                "category": ambiguity.category,
                "default": self._get_default_assumption(ambiguity.category),
                "reason": ambiguity.description
            })
        
        return ClarificationResult(
            needs_clarification=needs_clarification,
            ambiguities=ambiguities,
            questions=questions[:3] if mode == ClarificationMode.BALANCED else questions[:5],
            proposed_assumptions=proposed_assumptions,
            fallback_available=True,
            resolution_reason="Ambiguous request" if needs_clarification else "Clear request"
        )
    
    def _get_default_assumption(self, category: str) -> str:
        defaults = {
            "scope": "mvp_social_platform",
            "platform": "web_first",
            "features": "core_social_features",
            "scope_mvp": "mvp_first",
            "stack": "modern_fullstack"
        }
        return defaults.get(category, "default")


clarification_engine = ClarificationEngine()
