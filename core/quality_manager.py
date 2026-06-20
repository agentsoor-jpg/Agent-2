"""
Quality Manager - Validates agent outputs before accepting them
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class QualityVerdict(Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


@dataclass
class QualityResult:
    verdict: QualityVerdict
    quality_score: float
    issues: List[str]
    retry_recommended: bool
    summary: str


class QualityManager:
    def __init__(self):
        self._min_quality_threshold = 0.5
        self._history: Dict[str, QualityResult] = {}
    
    def evaluate(self, task_id: str, output: Any, expected_outcome: str = None) -> QualityResult:
        issues = []
        score = 1.0
        
        if output is None:
            issues.append("Output is None")
            score -= 0.5
        
        output_str = str(output) if output else ""
        
        if not output_str or output_str.strip() == "":
            issues.append("Empty output")
            score -= 0.4
        
        if len(output_str) < 10 and output_str.strip() != "":
            issues.append("Output too short (possible incomplete)")
            score -= 0.2
        
        if output_str.count('error') > 3:
            issues.append("Multiple error mentions detected")
            score -= 0.3
        
        if self._is_duplicate(output_str, task_id):
            issues.append("Duplicate output detected")
            score -= 0.4
        
        if expected_outcome and expected_outcome.lower() not in output_str.lower():
            missing = True
            for keyword in expected_outcome.lower().split()[:3]:
                if keyword in output_str.lower():
                    missing = False
                    break
            if missing:
                issues.append(f"Output doesn't match expected outcome")
                score -= 0.3
        
        verdict = QualityVerdict.ACCEPTED
        retry = False
        if score < self._min_quality_threshold:
            verdict = QualityVerdict.REJECTED
            retry = True
        elif score < 0.7:
            verdict = QualityVerdict.NEEDS_REVIEW
            retry = True
        
        self._history[task_id] = QualityResult(
            verdict=verdict,
            quality_score=max(0.0, score),
            issues=issues,
            retry_recommended=retry,
            summary=f"Quality score: {score:.2f}, Issues: {len(issues)}"
        )
        
        return self._history[task_id]
    
    def _is_duplicate(self, output: str, task_id: str) -> bool:
        prev = self._history.get(task_id)
        if prev and prev.verdict == QualityVerdict.REJECTED:
            if prev.issues == ["Duplicate output detected"]:
                return True
        return False
    
    def get_history(self, task_id: str) -> Optional[QualityResult]:
        return self._history.get(task_id)
    
    def get_average_score(self) -> float:
        if not self._history:
            return 0.0
        return sum(r.quality_score for r in self._history.values()) / len(self._history)


quality_manager = QualityManager()
