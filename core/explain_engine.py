"""
Explain Engine - Provides human-readable explanations of workflow execution
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Decision:
    step: str
    decision: str
    reason: str
    timestamp: float = field(default_factory=lambda: datetime.now().timestamp)


class ExplainEngine:
    def __init__(self):
        self._decision_hooks = []
    
    def explain_workflow(self, workflow_data: Dict, detail: str = "summary") -> Dict:
        goal = workflow_data.get("goal", "")
        intent = workflow_data.get("intent", {})
        scope = workflow_data.get("scope", {})
        assumptions = workflow_data.get("assumptions", [])
        decisions = workflow_data.get("decisions", [])
        agent_assignments = workflow_data.get("agent_assignments", {})
        quality_scores = workflow_data.get("quality_scores", {})
        errors = workflow_data.get("errors", [])
        phases_summary = workflow_data.get("phases_summary", [])
        
        # Build decision explanation
        decision_explanations = []
        for decision in decisions:
            decision_explanations.append({
                "step": decision.get("step", ""),
                "decision": decision.get("decision", ""),
                "reason": decision.get("reason", ""),
                "timestamp": decision.get("timestamp", 0)
            })
        
        # Build agent explanation
        agent_explanations = []
        for agent_id, task_count in self._count_agents(agent_assignments).items():
            agent_explanations.append({
                "agent": agent_id,
                "tasks_assigned": task_count,
                "role": self._get_agent_role(agent_id)
            })
        
        # Build quality explanation
        quality_explanations = []
        for task_id, score in quality_scores.items():
            quality_explanations.append({
                "task_id": task_id,
                "quality_score": score,
                "verdict": "accepted" if score >= 0.5 else "needs_review"
            })
        
        result = {
            "workflow_id": workflow_data.get("workflow_id", ""),
            "goal": goal,
            "intent": {
                "task_type": intent.get("task_type", "unknown"),
                "complexity": intent.get("complexity", "unknown")
            },
            "scope": scope,
            "assumptions": assumptions,
            "decisions": decision_explanations,
            "agents_used": agent_explanations,
            "quality_checks": quality_explanations,
            "errors": errors,
            "final_summary": self._generate_summary(workflow_data)
        }
        
        if detail == "full":
            result["phases"] = phases_summary
            result["detailed_trace"] = workflow_data.get("execution_trace", [])
        
        return result
    
    def to_markdown(self, workflow_data: Dict, detail: str = "summary") -> str:
        explanation = self.explain_workflow(workflow_data, detail)
        
        md = f"# Workflow Explanation\n\n"
        md += f"**Workflow ID:** {explanation['workflow_id']}\n"
        md += f"**Goal:** {explanation['goal']}\n\n"
        
        md += "## Intent\n"
        md += f"- Task Type: {explanation['intent']['task_type']}\n"
        md += f"- Complexity: {explanation['intent']['complexity']}\n\n"
        
        md += "## Assumptions Applied\n"
        for assumption in explanation.get("assumptions", []):
            md += f"- **{assumption.get('key', '')}**: {assumption.get('value', '')}\n"
            md += f"  - Reason: {assumption.get('reason', '')}\n"
        
        md += "\n## Decisions Made\n"
        for decision in explanation.get("decisions", []):
            md += f"### {decision['step']}\n"
            md += f"- Decision: {decision['decision']}\n"
            md += f"- Reason: {decision['reason']}\n\n"
        
        md += "\n## Agents Used\n"
        for agent in explanation.get("agents_used", []):
            md += f"- {agent['agent']}: {agent['tasks_assigned']} tasks ({agent['role']})\n"
        
        md += "\n## Quality Checks\n"
        for check in explanation.get("quality_checks", []):
            md += f"- {check['task_id']}: {check['quality_score']:.2f} ({check['verdict']})\n"
        
        if explanation.get("errors"):
            md += "\n## Errors Encountered\n"
            for error in explanation["errors"]:
                md += f"- {error}\n"
        
        md += f"\n## Final Summary\n"
        md += f"{explanation['final_summary']}\n"
        
        return md
    
    def _count_agents(self, assignments: Dict) -> Dict[str, int]:
        counts = {}
        for task_id, agent_id in assignments.items():
            counts[agent_id] = counts.get(agent_id, 0) + 1
        return counts
    
    def _get_agent_role(self, agent_id: str) -> str:
        roles = {
            "openhands": "Autonomous execution and complex tasks",
            "aider": "Precision code editing",
            "bolt": "Frontend/UI generation",
            "replit": "Testing and sandbox"
        }
        return roles.get(agent_id, "General purpose")
    
    def _generate_summary(self, workflow_data: Dict) -> str:
        success = workflow_data.get("success", False)
        errors = workflow_data.get("errors", [])
        
        if success and not errors:
            return "Workflow completed successfully with all goals achieved."
        elif success and errors:
            return f"Workflow completed with {len(errors)} minor issues that were resolved."
        else:
            return f"Workflow encountered issues. {len(errors)} errors were logged."


explain_engine = ExplainEngine()
