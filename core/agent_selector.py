"""
Agent Selector - Selects the best agent for each subtask
"""
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class AgentType(Enum):
    OPENHANDS = "openhands"
    AIDER = "aider"
    BOLT = "bolt"
    REPLIT = "replit"


@dataclass
class AgentCapability:
    agent: AgentType
    capabilities: List[str]
    max_concurrent: int = 1
    can_create_files: bool = False
    can_edit_existing: bool = False
    best_for: List[str] = None
    
    def __post_init__(self):
        if self.best_for is None:
            self.best_for = []


AGENT_CAPABILITIES = {
    AgentType.OPENHANDS: AgentCapability(
        agent=AgentType.OPENHANDS,
        capabilities=["AUTONOMOUS_EXECUTION", "CODE_REVIEW", "DEBUGGING", "ARCHITECTURE", "CODE_GENERATION"],
        max_concurrent=1,
        can_create_files=True,
        can_edit_existing=True,
        best_for=["full_app_build", "api_build", "refactor", "review", "deployment"]
    ),
    AgentType.AIDER: AgentCapability(
        agent=AgentType.AIDER,
        capabilities=["PRECISION_EDITING", "REFACTORING", "BUG_FIXING"],
        max_concurrent=2,
        can_create_files=False,
        can_edit_existing=True,
        best_for=["bug_fix", "refactor", "api_build"]
    ),
    AgentType.BOLT: AgentCapability(
        agent=AgentType.BOLT,
        capabilities=["UI_GENERATION", "FRONTEND_DEVELOPMENT", "PROTOTYPING"],
        max_concurrent=1,
        can_create_files=True,
        can_edit_existing=False,
        best_for=["frontend_build", "full_app_build"]
    ),
    AgentType.REPLIT: AgentCapability(
        agent=AgentType.REPLIT,
        capabilities=["TESTING", "VERIFICATION", "EXECUTION", "SANDBOX"],
        max_concurrent=2,
        can_create_files=False,
        can_edit_existing=False,
        best_for=["testing", "debugging"]
    )
}


@dataclass
class SelectionResult:
    selected_agent: AgentType
    fallback_agent: Optional[AgentType]
    reason: str
    confidence: float = 1.0


class AgentSelector:
    def __init__(self):
        self._active_assignments: Dict[AgentType, int] = {a: 0 for a in AgentType}
    
    def select(self, required_capabilities: List[str], task_type: str = None) -> SelectionResult:
        candidates = []
        
        for agent_type, cap in AGENT_CAPABILITIES.items():
            if self._active_assignments.get(agent_type, 0) >= cap.max_concurrent:
                continue
            
            match_count = sum(1 for cap_req in required_capabilities if cap_req in cap.capabilities)
            if match_count > 0:
                candidates.append((agent_type, cap, match_count))
        
        if not candidates:
            fallback = AgentType.OPENHANDS
            return SelectionResult(
                selected_agent=fallback,
                fallback_agent=None,
                reason="No exact match, using OpenHands as fallback"
            )
        
        candidates.sort(key=lambda x: (x[2], len(x[1].capabilities)), reverse=True)
        best_agent, best_cap, match_score = candidates[0]
        
        fallback = self._get_fallback(best_agent)
        reason = f"Matched {match_score}/{len(required_capabilities)} capabilities"
        if task_type and task_type in best_cap.best_for:
            reason += f", best for {task_type}"
        
        return SelectionResult(
            selected_agent=best_agent,
            fallback_agent=fallback,
            reason=reason,
            confidence=match_score / len(required_capabilities) if required_capabilities else 0.5
        )
    
    def _get_fallback(self, primary: AgentType) -> Optional[AgentType]:
        fallback_map = {
            AgentType.OPENHANDS: AgentType.AIDER,
            AgentType.AIDER: AgentType.OPENHANDS,
            AgentType.BOLT: AgentType.OPENHANDS,
            AgentType.REPLIT: AgentType.OPENHANDS
        }
        return fallback_map.get(primary)
    
    def assign_agent(self, agent_type: AgentType):
        self._active_assignments[agent_type] = self._active_assignments.get(agent_type, 0) + 1
    
    def release_agent(self, agent_type: AgentType):
        if self._active_assignments.get(agent_type, 0) > 0:
            self._active_assignments[agent_type] -= 1
    
    def get_status(self) -> Dict[str, int]:
        return {a.value: c for a, c in self._active_assignments.items()}


agent_selector = AgentSelector()
