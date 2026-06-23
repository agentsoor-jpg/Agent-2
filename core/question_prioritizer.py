"""
Question Prioritizer - Ranks and limits clarification questions
"""

# --- Standard library imports ---
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional


class QuestionPriority(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class QuestionPrioritizer:
    def __init__(self, max_critical: int = 3, max_strict: int = 5):
        self.max_critical = max_critical
        self.max_strict = max_strict

    def prioritize(self, questions: List[str], mode: str = "balanced") -> List[str]:
        if mode == "auto_assume":
            return []
        if mode == "blueprint_only":
            return questions[:1] if questions else []

        max_questions = self.max_critical if mode == "balanced" else self.max_strict

        return questions[:max_questions]

    def should_proceed(self, questions_count: int, mode: str) -> bool:
        if mode == "auto_assume":
            return True
        if mode == "blueprint_only":
            return True
        return questions_count <= (self.max_critical if mode == "balanced" else self.max_strict)


question_prioritizer = QuestionPrioritizer()
