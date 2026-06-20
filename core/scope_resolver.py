"""
Scope Resolver - Classifies project size and decides execution path
"""
from typing import Dict, Optional
from enum import Enum


class ScopeSize(Enum):
    TINY = "tiny"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    ENTERPRISE = "enterprise"


class ExecutionPath(Enum):
    DIRECT = "direct"
    CLARIFICATION = "clarification"
    BLUEPRINT = "blueprint"
    ROADMAP_STAGED = "roadmap_staged"


class ScopeResolver:
    def __init__(self):
        self._tiny_keywords = ["fix", "bug", "typo", "small", "simple"]
        self._small_keywords = ["api", "endpoint", "single", "crud"]
        self._medium_keywords = ["feature", "module", "service", "component"]
        self._large_keywords = ["platform", "system", "app", "full", "complete"]
        self._enterprise_keywords = ["enterprise", "nationwide", "worldwide", "erp", "crm"]
    
    def resolve(self, goal: str) -> Dict:
        goal_lower = goal.lower()
        size = self._classify_size(goal_lower)
        path = self._determine_path(size, goal_lower)
        
        return {
            "size": size.value,
            "execution_path": path.value,
            "requires_roadmap": path in [ExecutionPath.BLUEPRINT, ExecutionPath.ROADMAP_STAGED],
            "requires_clarification": path in [ExecutionPath.CLARIFICATION, ExecutionPath.ROADMAP_STAGED],
            "direct_execution_allowed": path == ExecutionPath.DIRECT,
            "estimated_phases": self._estimate_phases(size)
        }
    
    def _classify_size(self, goal: str) -> ScopeSize:
        if any(k in goal for k in self._enterprise_keywords):
            return ScopeSize.ENTERPRISE
        if any(k in goal for k in self._large_keywords):
            return ScopeSize.LARGE
        if any(k in goal for k in self._medium_keywords):
            return ScopeSize.MEDIUM
        if any(k in goal for k in self._small_keywords):
            return ScopeSize.SMALL
        return ScopeSize.TINY
    
    def _determine_path(self, size: ScopeSize, goal: str) -> ExecutionPath:
        if size == ScopeSize.TINY:
            return ExecutionPath.DIRECT
        if size == ScopeSize.SMALL:
            return ExecutionPath.DIRECT
        if size == ScopeSize.MEDIUM:
            return ExecutionPath.CLARIFICATION
        if size == ScopeSize.LARGE:
            return ExecutionPath.ROADMAP_STAGED
        return ExecutionPath.BLUEPRINT
    
    def _estimate_phases(self, size: ScopeSize) -> int:
        phases = {ScopeSize.TINY: 1, ScopeSize.SMALL: 2, ScopeSize.MEDIUM: 3, ScopeSize.LARGE: 6, ScopeSize.ENTERPRISE: 12}
        return phases.get(size, 3)


scope_resolver = ScopeResolver()
