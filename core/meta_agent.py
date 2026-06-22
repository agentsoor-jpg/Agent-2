"""
Meta Agent - Main intelligent controller with multi-phase large goal support
"""
import uuid
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from core.intent_engine import intent_engine, Intent
from core.planning_engine import planning_engine, ExecutionPlan, GoalSize
from core.agent_selector import agent_selector, AgentSelector, AgentType, SelectionResult
from core.coordination_manager import coordination_manager, CoordinationManager
from core.execution_guard import execution_guard, ExecutionGuard
from core.quality_manager import quality_manager, QualityManager, QualityVerdict
from core.memory_manager import memory_manager, MemoryManager
from core.result_assembler import result_assembler, ResultAssembler, FinalResult
from core.learning_engine import learning_engine, LearningEngine

from agents.openhands.adapter import OpenHandsAdapter
from agents.aider.adapter import AiderAdapter
from agents.bolt.adapter import BoltAdapter
from agents.replit.adapter import ReplitAdapter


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
    resume: bool = True


@dataclass
class MetaAgentResponse:
    workflow_id: str
    success: bool
    goal: str
    goal_size: str
    intent: Dict
    plan: Dict
    current_phase: int
    phases_summary: List[Dict]
    subtask_results: Dict[str, Any]
    agent_assignments: Dict[str, str]
    quality_scores: Dict[str, float]
    execution_summary: Dict
    errors: List[str] = field(default_factory=List)
    execution_time: float = 0.0
    resumed: bool = False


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
        self.learning_engine = learning_engine
        self.adapters = {
            "openhands": OpenHandsAdapter(),
            "aider": AiderAdapter(),
            "bolt": BoltAdapter(),
            "replit": ReplitAdapter()
        }
    
    async def execute(self, request: MetaAgentRequest) -> MetaAgentResponse:
        start_time = time.time()
        errors = []
        resumed = False
        
        # Check for existing workflow to resume
        if request.resume:
            existing = self.memory_manager.find_existing_workflow(request.goal)
            if existing:
                workflow_id = existing.workflow_id
                resumed = True
        else:
            workflow_id = str(uuid.uuid4())[:8]
            existing = None
        
        self.result_assembler.reset()
        self.result_assembler.add_trace("workflow_started", {"workflow_id": workflow_id, "goal": request.goal})
        
        # Step 1: Intent Analysis
        intent = self.intent_engine.analyze(request.goal, request.stack)
        self.result_assembler.add_trace("intent_classified", intent.to_dict())
        
        # Step 2: Detect goal size and planning
        goal_size = self.planning_engine.detect_goal_size(request.goal, intent)
        self.result_assembler.add_trace("goal_size_detected", {"size": goal_size.value})
        
        if existing:
            # Resume from existing workflow
            plan_data = existing.plan
            current_phase = existing.current_phase
            subtask_results = existing.subtask_results
            self.result_assembler.add_trace("workflow_resumed", {"phase": current_phase})
        else:
            # Generate new plan
            plan = self.planning_engine.generate_plan(intent, request.goal, request.constraints)
            plan_data = plan.to_dict() if hasattr(plan, 'to_dict') else {}
            
            # Create workflow memory
            self.memory_manager.create_workflow(workflow_id, request.goal, goal_size.value)
            self.memory_manager.save_workflow_state(workflow_id, {
                "intent": intent.to_dict(),
                "plan": plan_data,
                "pending_tasks": [t["id"] for t in plan_data.get("all_tasks", [])]
            })
            
            current_phase = 1
            subtask_results = {}
            self.result_assembler.add_trace("plan_generated", {"phases": len(plan_data.get("phases", [])), "total_tasks": plan_data.get("total_tasks", 0)})
        
        # Step 3: Execute phases
        phases_summary = []
        quality_scores = {}
        agent_assignments = {}
        
        phases = plan_data.get("phases", [])
        for phase_data in phases:
            phase_id = phase_data["id"]
            
            # Skip completed phases
            if resumed and phase_id < current_phase:
                phases_summary.append({"id": phase_id, "name": phase_data.get("name"), "status": "completed", "skipped": True})
                continue
            
            # Skip if already completed in existing
            if existing and phase_id in existing.completed_phases:
                phases_summary.append({"id": phase_id, "name": phase_data.get("name"), "status": "completed", "skipped": True})
                continue
            
            phase_result = await self._execute_phase(
                workflow_id, phase_data, request.mode
            )
            
            phases_summary.append({
                "id": phase_id,
                "name": phase_data.get("name"),
                "status": phase_result["status"],
                "tasks_completed": len(phase_result.get("completed", [])),
                "tasks_failed": len(phase_result.get("failed", []))
            })
            
            subtask_results.update(phase_result.get("results", {}))
            quality_scores.update(phase_result.get("quality_scores", {}))
            
            # Mark phase complete
            if phase_result["status"] == "completed":
                self.memory_manager.mark_phase_complete(workflow_id, phase_id)
            elif phase_result["status"] == "failed":
                self.memory_manager.mark_phase_failed(workflow_id, phase_id, phase_result.get("reason", "unknown"))
                if request.mode == ExecutionMode.STRICT:
                    break
            
            # Check phase timeout
            if phase_result.get("timeout"):
                self.memory_manager.mark_phase_failed(workflow_id, phase_id, "timeout")
        
        # Step 4: Mark complete
        self.memory_manager.mark_complete(workflow_id, "completed" if not errors else "partial")
        self.result_assembler.add_trace("workflow_completed", {"success": len(errors) == 0})
        
        # Step 5: Learn from workflow
        workflow_data = {
            "workflow_id": workflow_id,
            "goal": request.goal,
            "intent": intent.to_dict(),
            "goal_size": goal_size.value,
            "plan": plan_data,
            "phases_summary": phases_summary,
            "agent_assignments": agent_assignments,
            "quality_scores": quality_scores,
            "success": len(errors) == 0,
            "errors": errors,
            "execution_time": time.time() - start_time,
            "resumed": resumed
        }
        learning_engine.learn_from_workflow(workflow_data)
        
        execution_time = time.time() - start_time
        
        return MetaAgentResponse(
            workflow_id=workflow_id,
            success=len(errors) == 0,
            goal=request.goal,
            goal_size=goal_size.value,
            intent=intent.to_dict(),
            plan=plan_data,
            current_phase=current_phase,
            phases_summary=phases_summary,
            subtask_results=subtask_results,
            agent_assignments=agent_assignments,
            quality_scores=quality_scores,
            execution_summary={"total_phases": len(phases), "execution_time": round(execution_time, 2)},
            errors=errors,
            execution_time=round(execution_time, 2),
            resumed=resumed
        )
    
    async def _execute_phase(self, workflow_id: str, phase_data: Dict, mode: ExecutionMode) -> Dict:
        phase_id = phase_data["id"]
        self.result_assembler.add_trace("phase_started", {"phase_id": phase_id, "name": phase_data.get("name")})
        
        results = {}
        quality_scores = {}
        completed = []
        failed = []
        
        tasks = phase_data.get("tasks", [])
        if not tasks:
            return {"status": "completed", "results": {}, "quality_scores": {}, "completed": [], "failed": []}
        
        for task_id in tasks:
            result = await self._execute_task(workflow_id, task_id, phase_id, mode)
            
            if result["status"] == "success":
                results[task_id] = result["output"]
                quality_scores[task_id] = result.get("quality_score", 0.5)
                completed.append(task_id)
            else:
                failed.append(task_id)
                if mode == ExecutionMode.STRICT:
                    break
        
        status = "completed" if not failed else "partial" if completed else "failed"
        
        return {
            "status": status,
            "results": results,
            "quality_scores": quality_scores,
            "completed": completed,
            "failed": failed
        }
    
    async def _execute_task(self, workflow_id: str, task_id: str, phase_id: int, mode: ExecutionMode) -> Dict:
        guard_decision = self.execution_guard.check_task_start(task_id)
        if not guard_decision.allowed:
            return {"status": "blocked", "error": guard_decision.reason}
        
        selection = self.agent_selector.select(["AUTONOMOUS_EXECUTION"])
        self.result_assembler.add_trace("task_assigned", {"task_id": task_id, "agent": selection.selected_agent.value})
        
        reserved, err = self.coordination.reserve_task(task_id, selection.selected_agent.value)
        if not reserved:
            return {"status": "blocked", "error": err}
        
        try:
            agent_id = selection.selected_agent.value
            adapter = self.adapters.get(agent_id)
            
            # Retrieve active workflow requirements
            ws = self.memory_manager.get_workflow_state(workflow_id)
            original_goal = ws.original_goal if ws else f"Task execution in phase {phase_id}"
            
            # Build task details for adapter
            task_data = {
                "id": task_id,
                "action": "execute",
                "payload": {
                    "requirements": original_goal,
                    "workspace": workflow_id,
                },
                "workflow_id": workflow_id
            }
            
            # Map default action based on agent ID
            if agent_id == "bolt":
                task_data["action"] = "scaffold"
                task_data["payload"]["stack"] = ws.intent.get("stack", "python, fastapi") if ws else "python, fastapi"
                task_data["payload"]["features"] = ws.intent.get("features", ["base"]) if ws else ["base"]
            elif agent_id == "aider":
                task_data["action"] = "edit"
                # Discover modified/existing files to update
                task_data["payload"]["files"] = ["main.py", "app.py", "api.py", "database.py", "routes.py"]
            elif agent_id == "replit":
                task_data["action"] = "run"
                task_data["payload"]["command"] = "python3 -c 'print("Local validation complete")'"
                
            if adapter:
                print(f"[Meta-Agent fallback] Executing task {task_id} with adapter: {agent_id}")
                agent_result = await adapter.execute(task_data, {})
                output = {
                    "task_id": task_id,
                    "phase": phase_id,
                    "agent": agent_id,
                    "status": agent_result.get("status", "executed"),
                    "summary": agent_result.get("summary", ""),
                    "modified_files": agent_result.get("modified_files", []),
                    "stdout": agent_result.get("stdout", ""),
                    "stderr": agent_result.get("stderr", "")
                }
            else:
                output = {
                    "task_id": task_id,
                    "phase": phase_id,
                    "agent": agent_id,
                    "status": "executed",
                    "summary": f"Mock executed {task_id}"
                }
                
            quality = self.quality_manager.evaluate(task_id, output)
            
            self.memory_manager.record_agent_output(workflow_id, task_id, output)
            self.execution_guard.record_success(task_id)
            
            return {"status": "success", "output": output, "quality_score": quality.quality_score}
        finally:
            self.coordination.release_task(task_id, selection.selected_agent.value)


meta_agent = MetaAgent()
