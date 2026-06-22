"""Simple workflow engine that runs tasks sequentially using Router and PubSub."""
from loguru import logger
from planning.dependency_resolver import resolve_dependencies
from verification.completeness_checker import check_completeness

class WorkflowEngine:
    def __init__(self, router=None, pubsub=None):
        self.router = router
        self.pubsub = pubsub

    def run_workflow(self, workflow: dict):
        tasks = workflow.get("tasks", [])
        ordered = resolve_dependencies(tasks)
        results = {}
        for task in ordered:
            agent = task.get("agent")
            payload = task.get("input", {})
            logger.info(f"Dispatching task {task.get('id')} to agent {agent}")
            # publish via pubsub if available
            if self.pubsub:
                topic = f"agent:{agent}:in"
                self.pubsub.publish(topic, payload if isinstance(payload, str) else str(payload))
                results[task.get("id")] = {"status": "published"}
            else:
                # naive local execution
                results[task.get("id")] = {"status": "no_pubsub"}

        # after execution, run a simple completeness check
        ok = check_completeness(results)
        return {"results": results, "complete": ok}
