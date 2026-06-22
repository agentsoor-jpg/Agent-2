"""Completeness checker to validate workflow outputs."""

def check_completeness(results: dict) -> bool:
    # Simple heuristic: all tasks must have a status
    if not isinstance(results, dict):
        return False
    for k, v in results.items():
        if not isinstance(v, dict) or "status" not in v:
            return False
    return True
