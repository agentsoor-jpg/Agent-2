"""
Meta Agent - Main intelligent controller above existing agent system
"""
import uuid
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from core.intent_engine import intent_engine, Intent
from core.planning_engine import planning_engine, ExecutionPlan, Subtask
from core.agent_selector import agent_selector, AgentSelector, AgentType, SelectionResult
from core.coordination_manager import coordination_manager, CoordinationManager
from core.execution_guard import execution_guard, ExecutionGuard
from core.quality_manager import quality_manager, QualityManager, QualityVerdict
from core.memory_manager import memory_manager, MemoryManager
from core.result_assembler import result_assembler, ResultAssembler, FinalResult


class ExecutionMode(Enum):
    SAFE = "safe"
    FAST = "fast"
    STRICT = "strict"


@dataclass
class MetaAgentRequest:
    goal: str
    stack: Optional[str] = None
    constraints: Optional[Dict] = None
    mode: ExecutionMode = ExecutionMode.SAFE


@dataclass
class MetaAgentResponse:
    workflow_id: str
    success: bool
    intent: Dict
    plan: Dict
    subtask_results: Dict[str, Any]
    agent_assignments: Dict[str, str]
    quality_scores: Dict[str, float]
    execution_summary: Dict
    errors: List[str] = field(default_factory=list)
    execution_time: float = 0.0


class MetaAgent:
    def __init__(self):
        self.intent_engine = intent_engine
        self.planning_engine = planning_engine
        self.agent_selector = agent_selector
        self.coordination = coordination_manager
        self.execution_guard = execution_guard
        self.quality_manager = quality_manager
        self.memory_manager = memory_manager
        self.result_assembler = result_assembler
    
    async def execute(self, request: MetaAgentRequest) -> MetaAgentResponse:
        workflow_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        errors = []
        subtask_results = {}
        agent_assignments = {}
        quality_scores = {}
        
        try:
            self.result_assembler.reset()
            self.result_assembler.add_trace("workflow_started", {"workflow_id": workflow_id, "goal": request.goal})
            
            # Step 1: Intent Analysis
            intent = self.intent_engine.analyze(request.goal, request.stack)
            self.result_assembler.add_trace("intent_classified", intent.to_dict())
            
            # Step 2: Planning
            plan = self.planning_engine.generate_plan(intent, request.goal, request.constraints)
            self.result_assembler.add_trace("plan_generated", {"phases": len(plan.phases), "subtasks": len(plan.subtasks)})
            
            # Step 3: Create workflow memory
            workflow_state = self.memory_manager.create_workflow(workflow_id, request.goal)
            self.memory_manager.save_workflow_state(workflow_id, {
                "intent": intent.to_dict(),
                "plan": plan.to_dict()
            })
            
            # Step 4: Execute subtasks sequentially
            for subtask in plan.subtasks:
                result = await self._execute_subtask(
                    workflow_id, subtask, intent, request.mode
                )
                
                if result["status"] == "success":
                    subtask_results[subtask.id] = result["output"]
                    quality_scores[subtask.id] = result["quality_score"]
                else:
                    errors.append(result.get("error", "Unknown error"))
                    if request.mode == ExecutionMode.STRICT:
                        break
            
            # Step 5: Record agent assignments
            for task_id, subtask in zip(subtask_results.keys(), plan.subtasks[:len(subtask_results)]):
                self.memory_manager.assign_agent(workflow_id, task_id, subtask.assigned_agent or "unknown")
            
            # Step 6: Mark complete
            self.memory_manager.mark_complete(workflow_id, "completed" if not errors else "partial")
            self.result_assembler.add_trace("workflow_completed", {"success": len(errors) == 0})
            
        except Exception as e:
            errors.append(str(e))
            self.result_assembler.add_trace("workflow_failed", {"error": str(e)})
        
        # Step 7: Build final result
        final_result = self.result_assembler.build(
            subtask_results,
            quality_scores,
            agent_assignments,
            errors
        )
        
        execution_time = time.time() - start_time
        
        return MetaAgentResponse(
            workflow_id=workflow_id,
            success=final_result.success,
            intent=intent.to_dict() if 'intent' in dir() else {},
            plan=plan.to_dict() if 'plan' in dir() else {},
            subtask_results=subtask_results,
            agent_assignments=agent_assignments,
            quality_scores=quality_scores,
            execution_summary=final_result.execution_summary,
            errors=errors,
            execution_time=round(execution_time, 2)
        )
    
    async def _execute_subtask(
        self,
        workflow_id: str,
        subtask: Subtask,
        intent: Intent,
        mode: ExecutionMode
    ) -> Dict[str, Any]:
        # Check execution guard
        guard_decision = self.execution_guard.check_task_start(subtask.id)
        if not guard_decision.allowed:
            return {"status": "blocked", "error": guard_decision.reason}
        
        # Select agent
        selection = self.agent_selector.select(subtask.required_capabilities)
        subtask.assigned_agent = selection.selected_agent.value
        
        self.result_assembler.add_trace("subtask_assigned", {
            "task_id": subtask.id,
            "agent": selection.selected_agent.value,
            "reason": selection.reason
        })
        
        # Reserve task in coordination
        reserved, err = self.coordination.reserve_task(
            subtask.id,
            selection.selected_agent.value,
            subtask.target_files
        )
        
        if not reserved:
            return {"status": "blocked", "error": err}
        
        try:
            # Simulate agent execution (will be replaced with actual dispatcher call)
            output = {
                "task_id": subtask.id,
                "agent": selection.selected_agent.value,
                "description": subtask.description,
                "status": "executed",
                "modified_files": subtask.target_files
            }
            
            # Evaluate quality
            quality = self.quality_manager.evaluate(subtask.id, output)
            quality_scores = {subtask.id: quality.quality_score}
            
            if quality.verdict == QualityVerdict.REJECTED:
                if self.execution_guard.should_fallback(subtask.id) and selection.fallback_agent:
                    self.result_assembler.add_trace("retry_triggered", {
                        "task_id": subtask.id,
                        "fallback_to": selection.fallback_agent.value
                    })
                    self.execution_guard.record_retry(subtask.id)
                    return await self._execute_subtask(workflow_id, subtask, intent, mode)
                
                return {
                    "status": "failed",
                    "error": f"Quality rejected: {quality.summary}",
                    "quality_score": quality.quality_score
                }
            
            # Record in memory
            self.memory_manager.record_agent_output(workflow_id, subtask.id, output)
            self.execution_guard.record_success(subtask.id)
            
            return {
                "status": "success",
                "output": output,
                "quality_score": quality.quality_score
            }
            
        finally:
            self.coordination.release_task(subtask.id, selection.selected_agent.value)
            self.agent_selector.release_agent(selection.selected_agent)


meta_agent = MetaAgent()
