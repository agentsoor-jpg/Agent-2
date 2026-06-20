"""
Repo Evaluator - Scores and evaluates candidate repositories
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class LicenseStatus(Enum):
    ALLOWED = "allowed"
    WARN = "warn"
    REJECTED = "rejected"


ALLOWED_LICENSES = ["mit", "apache-2.0", "bsd-3-clause", "bsd-2-clause", "unlicense", "cc0-1.0"]
WARN_LICENSES = ["gpl-3.0", "gpl-2.0", "agpl-3.0"]


@dataclass
class EvaluationResult:
    approved: bool
    score: float
    strengths: List[str]
    risks: List[str]
    license: str
    license_status: LicenseStatus
    recommended_import_mode: str


class RepoEvaluator:
    MAX_SIZE_MB = 200
    
    def __init__(self):
        self._license_cache = {}
    
    def evaluate(self, candidate: Dict) -> EvaluationResult:
        strengths = []
        risks = []
        score = 0.0
        
        license = candidate.get("license", "unknown")
        license_status = self._check_license(license)
        
        if license_status == LicenseStatus.REJECTED:
            return EvaluationResult(
                approved=False, score=0.0, strengths=[],
                risks=["Repository has no acceptable license"],
                license=license, license_status=license_status,
                recommended_import_mode="none"
            )
        
        if license_status == LicenseStatus.WARN:
            risks.append(f"License '{license}' may have copyleft restrictions")
        
        strengths.append(f"License '{license}' is acceptable")
        
        stack = candidate.get("stack", [])
        if stack:
            score += 0.2
            strengths.append(f"Stack match: {', '.join(stack)}")
        
        complexity = candidate.get("complexity", "medium")
        if complexity in ["simple", "medium"]:
            score += 0.2
            strengths.append(f"Clean architecture: {complexity} complexity")
        else:
            risks.append(f"High complexity ({complexity}) may increase adaptation effort")
        
        size_mb = candidate.get("size_mb", 50)
        if size_mb > self.MAX_SIZE_MB:
            return EvaluationResult(
                approved=False, score=0.0, strengths=strengths,
                risks=[f"Repository too large ({size_mb}MB > {self.MAX_SIZE_MB}MB limit)"],
                license=license, license_status=license_status,
                recommended_import_mode="none"
            )
        
        feature_overlap = candidate.get("feature_overlap", 0.5)
        if feature_overlap >= 0.7:
            score += 0.3
            strengths.append(f"High feature overlap ({feature_overlap:.0%})")
        elif feature_overlap >= 0.4:
            score += 0.15
            strengths.append(f"Moderate feature overlap ({feature_overlap:.0%})")
        else:
            risks.append(f"Low feature overlap ({feature_overlap:.0%})")
        
        adaptation_difficulty = candidate.get("adaptation_difficulty", "medium")
        if adaptation_difficulty == "low":
            score += 0.15
            strengths.append("Low adaptation difficulty")
        elif adaptation_difficulty == "high":
            risks.append("High adaptation difficulty")
        
        if score >= 0.7:
            import_mode = "full"
        elif score >= 0.5:
            import_mode = "partial"
        else:
            import_mode = "scaffold_only"
        
        approved = score >= 0.4 and license_status != LicenseStatus.REJECTED
        
        return EvaluationResult(
            approved=approved, score=min(score, 1.0),
            strengths=strengths, risks=risks,
            license=license, license_status=license_status,
            recommended_import_mode=import_mode
        )
    
    def _check_license(self, license: str) -> LicenseStatus:
        license_lower = license.lower().replace(" ", "-") if license else ""
        
        if license_lower in ALLOWED_LICENSES:
            return LicenseStatus.ALLOWED
        if license_lower in WARN_LICENSES:
            return LicenseStatus.WARN
        if not license or license_lower == "no license" or license_lower == "unknown":
            return LicenseStatus.REJECTED
        return LicenseStatus.WARN


repo_evaluator = RepoEvaluator()
