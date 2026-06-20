"""
Execution Guard - Protects system from runaway execution
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from collections import defaultdict
import time


@dataclass
class GuardDecision:
    allowed: bool
    reason: str
    should_retry: bool = False
    fallback_recommended: bool = False


class ExecutionGuard:
    def __init__(
        self,
        max_retries: int = 3,
        max_loop_depth: int = 10,
        max_identical_outputs: int = 3,
        timeout_seconds: int = 600
    ):
        self.max_retries = max_retries
        self.max_loop_depth = max_loop_depth
        self.max_identical_outputs = max_identical_outputs
        self.timeout_seconds = timeout_seconds
        
        self._retry_count: Dict[str, int] = defaultdict(int)
        self._loop_depth: Dict[str, int] = defaultdict(int)
        self._output_history: Dict[str, List[str]] = defaultdict(list)
        self._task_start_times: Dict[str, float] = {}
        self._failed_tasks: Dict[str, int] = defaultdict(int)
    
    def check_task_start(self, task_id: str) -> GuardDecision:
        if task_id in self._failed_tasks and self._failed_tasks[task_id] >= self.max_retries:
            return GuardDecision(
                allowed=False,
                reason=f"Task {task_id} exceeded max retries ({self.max_retries})",
                should_retry=False
            )
        
        if self._loop_depth.get(task_id, 0) >= self.max_loop_depth:
            return GuardDecision(
                allowed=False,
                reason=f"Task {task_id} exceeded max loop depth ({self.max_loop_depth})",
                should_retry=False
            )
        
        self._task_start_times[task_id] = time.time()
        return GuardDecision(allowed=True, reason="Task allowed to start")
    
    def check_output(self, task_id: str, output: Any) -> GuardDecision:
        output_str = str(output)
        
        output_history = self._output_history[task_id]
        if len(output_history) >= self.max_identical_outputs:
            if all(o == output_str for o in output_history[-self.max_identical_outputs:]):
                self._failed_tasks[task_id] += 1
                return GuardDecision(
                    allowed=False,
                    reason=f"Repeated identical output detected for {task_id}",
                    should_retry=True,
                    fallback_recommended=True
                )
        
        output_history.append(output_str)
        if len(output_history) > 10:
            self._output_history[task_id] = output_history[-10:]
        
        if not output_str or output_str.strip() == "":
            self._failed_tasks[task_id] += 1
            return GuardDecision(
                allowed=False,
                reason="Empty or whitespace-only output",
                should_retry=True
            )
        
        return GuardDecision(allowed=True, reason="Output accepted")
    
    def check_timeout(self, task_id: str) -> Optional[GuardDecision]:
        if task_id in self._task_start_times:
            elapsed = time.time() - self._task_start_times[task_id]
            if elapsed > self.timeout_seconds:
                self._failed_tasks[task_id] += 1
                return GuardDecision(
                    allowed=False,
                    reason=f"Task {task_id} timed out after {elapsed:.0f}s",
                    should_retry=True
                )
        return None
    
    def increment_loop(self, task_id: str) -> bool:
        self._loop_depth[task_id] = self._loop_depth.get(task_id, 0) + 1
        if self._loop_depth[task_id] > self.max_loop_depth:
            return False
        return True
    
    def record_retry(self, task_id: str):
        self._retry_count[task_id] = self._retry_count.get(task_id, 0) + 1
        self._failed_tasks[task_id] = self._failed_tasks.get(task_id, 0) + 1
    
    def record_failure(self, task_id: str):
        self._failed_tasks[task_id] += 1
    
    def record_success(self, task_id: str):
        self._retry_count.pop(task_id, None)
        self._loop_depth.pop(task_id, None)
        self._output_history.pop(task_id, None)
        self._task_start_times.pop(task_id, None)
    
    def should_fallback(self, task_id: str) -> bool:
        return self._failed_tasks.get(task_id, 0) >= self.max_retries
    
    def get_status(self, task_id: str) -> Dict[str, Any]:
        return {
            'task_id': task_id,
            'retry_count': self._retry_count.get(task_id, 0),
            'loop_depth': self._loop_depth.get(task_id, 0),
            'failure_count': self._failed_tasks.get(task_id, 0),
            'elapsed_time': time.time() - self._task_start_times.get(task_id, time.time())
        }


execution_guard = ExecutionGuard()
