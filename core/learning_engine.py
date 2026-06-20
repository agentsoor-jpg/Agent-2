"""
Learning Engine - Self-learning system that improves Meta-Agent performance over time
"""
import json
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from pathlib import Path
from collections import defaultdict
import hashlib


@dataclass
class LearningRecord:
    workflow_id: str
    goal: str
    goal_hash: str
    intent_type: str
    goal_size: str
    decomposition: Dict
    agents_used: List[str]
    strategy_used: str
    success: bool
    success_score: float
    efficiency_score: float
    quality_score: float
    total_score: float
    execution_time: float
    retry_count: int
    phase_count: int
    failures: List[str]
    insights: List[str]
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentPerformance:
    agent_id: str
    task_types: List[str]
    success_count: int = 0
    failure_count: int = 0
    total_runs: int = 0
    avg_quality: float = 0.0
    avg_speed: float = 0.0
    score: float = 0.0


@dataclass
class StrategyInsight:
    strategy: str
    success_rate: float
    avg_execution_time: float
    recommended_for: List[str]
    success_count: int = 0


class LearningEngine:
    def __init__(
        self,
        storage_path: str = "state/learning",
        max_records: int = 1000,
        min_permanent: int = 100
    ):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.max_records = max_records
        self.min_permanent = min_permanent
        
        self.records: List[LearningRecord] = []
        self.agent_performance: Dict[str, AgentPerformance] = {}
        self.failure_patterns: Dict[str, List[str]] = defaultdict(list)
        self.strategy_insights: Dict[str, StrategyInsight] = {}
        self.success_patterns: Dict[str, List[str]] = defaultdict(list)
        
        self._load_learning_data()
    
    def _load_learning_data(self):
        records_file = self.storage_path / "records.json"
        if records_file.exists():
            try:
                data = json.loads(records_file.read_text())
                self.records = [LearningRecord(**r) for r in data.get("records", [])]
                self.agent_performance = {
                    k: AgentPerformance(**v) for k, v in data.get("agent_performance", {}).items()
                }
                self.failure_patterns = defaultdict(list, data.get("failure_patterns", {}))
                self.strategy_insights = {
                    k: StrategyInsight(**v) for k, v in data.get("strategy_insights", {}).items()
                }
            except Exception:
                pass
    
    def _save_learning_data(self):
        records_file = self.storage_path / "records.json"
        data = {
            "records": [asdict(r) for r in self.records],
            "agent_performance": {k: asdict(v) for k, v in self.agent_performance.items()},
            "failure_patterns": dict(self.failure_patterns),
            "strategy_insights": {k: asdict(v) for k, v in self.strategy_insights.items()}
        }
        records_file.write_text(json.dumps(data, indent=2))
    
    def _compute_goal_hash(self, goal: str) -> str:
        return hashlib.md5(goal.lower().strip().encode()).hexdigest()[:12]
    
    def learn_from_workflow(self, workflow_data: Dict) -> LearningRecord:
        goal = workflow_data.get("goal", "")
        goal_hash = self._compute_goal_hash(goal)
        
        agents_used = list(workflow_data.get("agent_assignments", {}).values())
        failures = workflow_data.get("errors", [])
        quality_scores = list(workflow_data.get("quality_scores", {}).values())
        execution_time = workflow_data.get("execution_time", 0)
        phases_summary = workflow_data.get("phases_summary", [])
        
        success = workflow_data.get("success", False)
        retry_count = sum(1 for f in failures if "retry" in f.lower())
        
        success_score = 1.0 if success else 0.0
        efficiency_score = max(0, 1.0 - (execution_time / 3600))
        quality_score = sum(quality_scores) / len(quality_scores) if quality_scores else 0.0
        total_score = (success_score * 0.4 + efficiency_score * 0.2 + quality_score * 0.4)
        
        record = LearningRecord(
            workflow_id=workflow_data.get("workflow_id", ""),
            goal=goal,
            goal_hash=goal_hash,
            intent_type=workflow_data.get("intent", {}).get("task_type", "unknown"),
            goal_size=workflow_data.get("goal_size", "medium"),
            decomposition=workflow_data.get("plan", {}),
            agents_used=agents_used,
            strategy_used=self._extract_strategy(workflow_data),
            success=success,
            success_score=success_score,
            efficiency_score=efficiency_score,
            quality_score=quality_score,
            total_score=total_score,
            execution_time=execution_time,
            retry_count=retry_count,
            phase_count=len(phases_summary),
            failures=failures,
            insights=self._generate_insights(workflow_data)
        )
        
        self.records.append(record)
        self._update_agent_performance(agents_used, success, quality_score, execution_time)
        self._update_patterns(record)
        self._prune_records()
        self._save_learning_data()
        
        return record
    
    def _extract_strategy(self, workflow_data: Dict) -> str:
        plan = workflow_data.get("plan", {})
        phases = plan.get("phases", [])
        if len(phases) >= 6:
            return "multi_phase_complete"
        elif len(phases) >= 3:
            return "multi_phase"
        return "single_phase"
    
    def _generate_insights(self, workflow_data: Dict) -> List[str]:
        insights = []
        if workflow_data.get("success"):
            insights.append("Workflow completed successfully")
        if workflow_data.get("resumed"):
            insights.append("Resumed from previous incomplete run")
        if len(workflow_data.get("errors", [])) > 0:
            insights.append(f"Encountered {len(workflow_data.get('errors', []))} errors")
        return insights
    
    def _update_agent_performance(self, agents: List[str], success: bool, quality: float, speed: float):
        for agent in agents:
            if agent not in self.agent_performance:
                self.agent_performance[agent] = AgentPerformance(
                    agent_id=agent, task_types=[], success_count=0, failure_count=0,
                    total_runs=0, avg_quality=0.0, avg_speed=0.0, score=0.0
                )
            
            perf = self.agent_performance[agent]
            perf.total_runs += 1
            if success:
                perf.success_count += 1
            else:
                perf.failure_count += 1
            
            n = perf.total_runs
            perf.avg_quality = (perf.avg_quality * (n - 1) + quality) / n
            perf.avg_speed = (perf.avg_speed * (n - 1) + speed) / n
            perf.score = (perf.success_count / n) * 0.6 + (perf.avg_quality) * 0.4
    
    def _update_patterns(self, record: LearningRecord):
        goal_hash = record.goal_hash
        
        if record.success:
            self.success_patterns[goal_hash].append(record.strategy_used)
        else:
            for failure in record.failures:
                self.failure_patterns[goal_hash].append(failure)
        
        if record.strategy_used not in self.strategy_insights:
            self.strategy_insights[record.strategy_used] = StrategyInsight(
                strategy=record.strategy_used,
                success_rate=0.0, avg_execution_time=0.0,
                recommended_for=[], success_count=0
            )
        
        si = self.strategy_insights[record.strategy_used]
        si.success_count += 1 if record.success else 0
        n = si.success_count
        si.success_rate = (si.success_rate * (n - 1) + (1.0 if record.success else 0.0)) / n
        si.avg_execution_time = (si.avg_execution_time * (n - 1) + record.execution_time) / n
    
    def _prune_records(self):
        if len(self.records) <= self.max_records:
            return
        
        sorted_records = sorted(self.records, key=lambda r: r.total_score)
        
        kept = []
        permanent_count = 0
        
        for record in sorted_records:
            if permanent_count < self.min_permanent:
                kept.append(record)
                permanent_count += 1
            elif len(self.records) - len(kept) >= self.max_records - self.min_permanent:
                if record.total_score >= 0.5:
                    kept.append(record)
            else:
                break
        
        self.records = kept
    
    def get_similar_past_strategies(self, goal: str, limit: int = 5) -> List[LearningRecord]:
        goal_hash = self._compute_goal_hash(goal)
        similar = []
        
        for record in self.records:
            if record.goal_hash == goal_hash:
                similar.append(record)
        
        if not similar:
            for record in self.records:
                if goal.lower() in record.goal.lower() or record.goal.lower() in goal.lower():
                    similar.append(record)
        
        return sorted(similar, key=lambda r: r.total_score, reverse=True)[:limit]
    
    def get_best_agent_for_task(self, task_type: str, intent_type: str = "") -> Optional[str]:
        candidates = []
        
        for agent_id, perf in self.agent_performance.items():
            if perf.total_runs < 2:
                continue
            candidates.append((agent_id, perf.score, perf.avg_quality))
        
        if not candidates:
            return None
        
        candidates.sort(key=lambda x: (x[1], x[2]), reverse=True)
        return candidates[0][0]
    
    def get_failure_patterns(self, task_type: str) -> List[str]:
        patterns = []
        for record in self.records:
            if not record.success and record.intent_type == task_type:
                patterns.extend(record.failures)
        return list(set(patterns))[:10]
    
    def should_modify_strategy(self, goal: str) -> bool:
        similar = self.get_similar_past_strategies(goal, limit=3)
        if not similar:
            return False
        
        recent_failures = sum(1 for r in similar if not r.success)
        if recent_failures >= 2:
            return True
        
        return False
    
    def get_optimized_strategy(self, goal: str) -> Optional[Dict]:
        similar = self.get_similar_past_strategies(goal, limit=5)
        if not similar:
            return None
        
        successful = [r for r in similar if r.success]
        if not successful:
            return None
        
        best = successful[0]
        return {
            "recommended_agent": self.get_best_agent_for_task(best.intent_type),
            "recommended_strategy": best.strategy_used,
            "known_failures": self.get_failure_patterns(best.intent_type),
            "confidence": len(successful) / len(similar)
        }
    
    def get_learning_summary(self) -> Dict:
        total = len(self.records)
        success_count = sum(1 for r in self.records if r.success)
        
        sorted_agents = sorted(
            self.agent_performance.items(),
            key=lambda x: x[1].score,
            reverse=True
        )
        
        sorted_strategies = sorted(
            self.strategy_insights.items(),
            key=lambda x: x[1].success_rate,
            reverse=True
        )
        
        return {
            "total_workflows": total,
            "success_count": success_count,
            "success_rate": success_count / total if total > 0 else 0,
            "agent_ranking": [
                {"agent": a, "score": p.score, "runs": p.total_runs}
                for a, p in sorted_agents[:5]
            ],
            "best_strategies": [
                {"strategy": s, "success_rate": si.success_rate}
                for s, si in sorted_strategies[:5]
            ],
            "avg_execution_time": sum(r.execution_time for r in self.records) / total if total > 0 else 0
        }
    
    def get_insights(self) -> Dict:
        patterns = []
        for record in self.records:
            if record.failures:
                for failure in record.failures[:2]:
                    patterns.append(f"{record.goal[:50]}: {failure}")
        
        optimization_opportunities = []
        for agent_id, perf in self.agent_performance.items():
            if perf.failure_count > perf.success_count:
                optimization_opportunities.append(
                    f"{agent_id} has more failures than successes"
                )
        
        return {
            "learned_patterns": patterns[:20],
            "optimization_opportunities": optimization_opportunities[:10],
            "improvement_suggestions": [
                "Strategies improve with repeated runs",
                "Agent selection adapts to task types",
                "Failure patterns are tracked and avoided"
            ]
        }
    
    def export_learning_data(self) -> Dict:
        return {
            "exported_at": time.time(),
            "records": [asdict(r) for r in self.records],
            "agent_performance": {k: asdict(v) for k, v in self.agent_performance.items()},
            "failure_patterns": dict(self.failure_patterns),
            "strategy_insights": {k: asdict(v) for k, v in self.strategy_insights.items()}
        }
    
    def import_learning_data(self, data: Dict) -> bool:
        try:
            self.records = [LearningRecord(**r) for r in data.get("records", [])]
            self.agent_performance = {
                k: AgentPerformance(**v) for k, v in data.get("agent_performance", {}).items()
            }
            self.failure_patterns = defaultdict(list, data.get("failure_patterns", {}))
            self.strategy_insights = {
                k: StrategyInsight(**v) for k, v in data.get("strategy_insights", {}).items()
            }
            self._save_learning_data()
            return True
        except Exception:
            return False
    
    def reset_learning_data(self):
        self.records = []
        self.agent_performance = {}
        self.failure_patterns = defaultdict(list)
        self.strategy_insights = {}
        self._save_learning_data()


learning_engine = LearningEngine()
