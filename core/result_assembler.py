"""
Result Assembler - Merges sub-results into final unified response
"""
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class AgentContribution:
    agent: str
    task_id: str
    output: Any
    quality_score: float
    files_modified: List[str] = field(default_factory=list)


@dataclass
class FinalResult:
    success: bool
    final_result: Any
    execution_summary: Dict
    agent_contributions: List[AgentContribution]
    quality_summary: Dict
    execution_trace: List[Dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class ResultAssembler:
    def __init__(self):
        self._traces: List[Dict] = []
    
    def reset(self):
        self._traces = []
    
    def add_trace(self, event: str, data: Dict):
        self._traces.append({"event": event, "data": data})
    
    def build(
        self,
        subtask_results: Dict[str, Dict],
        quality_scores: Dict[str, float],
        agent_assignments: Dict[str, str],
        errors: List[str] = None
    ) -> FinalResult:
        contributions = []
        total_quality = 0.0
        modified_files = set()
        
        for task_id, result in subtask_results.items():
            agent_id = agent_assignments.get(task_id, "unknown")
            quality = quality_scores.get(task_id, 0.0)
            total_quality += quality
            
            files = result.get("modified_files", []) if isinstance(result, dict) else []
            modified_files.update(files)
            
            contributions.append(AgentContribution(
                agent=agent_id,
                task_id=task_id,
                output=result,
                quality_score=quality,
                files_modified=files
            ))
        
        avg_quality = total_quality / len(subtask_results) if subtask_results else 0.0
        
        success = len(errors or []) == 0 and avg_quality >= 0.5
        
        final_output = self._merge_outputs(subtask_results)
        
        execution_summary = {
            "total_tasks": len(subtask_results),
            "completed_tasks": len([c for c in contributions if c.quality_score >= 0.5]),
            "failed_tasks": len([c for c in contributions if c.quality_score < 0.5]),
            "total_files_modified": len(modified_files),
            "average_quality": round(avg_quality, 2)
        }
        
        quality_summary = {
            "average_score": round(avg_quality, 2),
            "passed_threshold": avg_quality >= 0.5,
            "agent_breakdown": {
                c.agent: c.quality_score for c in contributions
            }
        }
        
        return FinalResult(
            success=success,
            final_result=final_output,
            execution_summary=execution_summary,
            agent_contributions=contributions,
            quality_summary=quality_summary,
            execution_trace=self._traces,
            errors=errors or []
        )
    
    def _merge_outputs(self, results: Dict[str, Any]) -> Dict:
        merged = {"subtasks": [], "summary": ""}
        
        for task_id, result in results.items():
            if isinstance(result, dict):
                merged["subtasks"].append({
                    "task_id": task_id,
                    "result": result
                })
        
        return merged


result_assembler = ResultAssembler()
