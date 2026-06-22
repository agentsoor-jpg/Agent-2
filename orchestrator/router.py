"""Router: resolve agent names to URLs using environment variables."""
import os

class Router:
    """Simple router that reads agent URLs from environment variables.
    Convention: AGENT_{NAME}_URL, e.g., AGENT_PLANNER_URL
    """
    def __init__(self):
        pass

    def get_agent_url(self, agent_name: str) -> str:
        key = f"AGENT_{agent_name.upper()}_URL"
        url = os.getenv(key)
        if url:
            return url
        # Fallback to OPENHANDS_URL/service-name pattern
        base = os.getenv("OPENHANDS_URL")
        if base:
            return f"{base.rstrip('/')}/{agent_name}"
        return None
