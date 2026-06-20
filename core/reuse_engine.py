"""
Reuse Engine - Decides whether to reuse or generate
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class ReuseStrategy(Enum):
    GENERATE_FROM_SCRATCH = "generate_from_scratch"
    USE_INTERNAL_TEMPLATE = "use_internal_template"
    IMPORT_EXTERNAL_REPO = "import_external_repo"
    HYBRID_IMPORT_AND_GENERATE = "hybrid_import_and_generate"


@dataclass
class ReuseDecision:
    strategy: ReuseStrategy
    confidence: float
    reasoning: str
    candidate_sources: List[Dict] = None
    adaptation_needed: bool = False


class ReuseEngine:
    def __init__(self):
        self._strategy_rules = {
            "tiny": ReuseStrategy.GENERATE_FROM_SCRATCH,
            "small": ReuseStrategy.GENERATE_FROM_SCRATCH,
        }
    
    def decide(self, goal: str, scope: Dict = None, assumptions: List[Dict] = None, stack: List[str] = None) -> ReuseDecision:
        scope = scope or {}
        assumptions = assumptions or []
        goal_lower = goal.lower()
        scope_size = scope.get("size", "medium")
        
        if scope_size in ["tiny", "small"]:
            return ReuseDecision(
                strategy=ReuseStrategy.GENERATE_FROM_SCRATCH,
                confidence=0.9,
                reasoning=f"Goal is {scope_size} - generation is faster than reuse"
            )
        
        for a in assumptions:
            if a.get("key") == "provided_repo_url":
                return ReuseDecision(
                    strategy=ReuseStrategy.IMPORT_EXTERNAL_REPO,
                    confidence=0.95,
                    reasoning="User provided explicit repository URL",
                    candidate_sources=[{"url": a.get("value"), "type": "user_provided"}]
                )
        
        if scope_size in ["large", "enterprise"]:
            return ReuseDecision(
                strategy=ReuseStrategy.HYBRID_IMPORT_AND_GENERATE,
                confidence=0.7,
                reasoning=f"Large goal ({scope_size}) - consider reusing matching components",
                adaptation_needed=True
            )
        
        return ReuseDecision(
            strategy=ReuseStrategy.USE_INTERNAL_TEMPLATE,
            confidence=0.6,
            reasoning="Medium goal - internal template may accelerate development"
        )


reuse_engine = ReuseEngine()
