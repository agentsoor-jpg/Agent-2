"""Claude (Anthropic) adapter — real API calls via httpx with retry and fallback."""

import os
import time
import logging
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
ANTHROPIC_TIMEOUT = float(os.getenv("ANTHROPIC_TIMEOUT", "120"))
MAX_TOKENS = int(os.getenv("ANTHROPIC_MAX_TOKENS", "4096"))


class ClaudeAdapter:
    """Adapter for Anthropic Claude API with structured output support."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.api_key = api_key or ANTHROPIC_API_KEY
        self.model = model or ANTHROPIC_MODEL
        self.base_url = base_url or ANTHROPIC_BASE_URL
        self._headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError)),
        reraise=True,
    )
    async def complete(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int | None = None,
        temperature: float = 0.7,
    ) -> dict[str, Any]:
        """Send a completion request to Claude. Returns structured response."""
        if not self.api_key:
            return {
                "success": False,
                "error": "ANTHROPIC_API_KEY not set",
                "content": "",
            }

        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens or MAX_TOKENS,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system

        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=ANTHROPIC_TIMEOUT) as client:
                resp = await client.post(
                    f"{self.base_url}/v1/messages",
                    json=payload,
                    headers=self._headers,
                )
                resp.raise_for_status()
                data = resp.json()
                duration = round(time.time() - start, 3)
                content = ""
                if data.get("content"):
                    content = "".join(
                        block.get("text", "") for block in data["content"] if block.get("type") == "text"
                    )
                return {
                    "success": True,
                    "content": content,
                    "model": data.get("model", self.model),
                    "usage": data.get("usage", {}),
                    "duration_s": duration,
                    "stop_reason": data.get("stop_reason", ""),
                }
        except httpx.HTTPStatusError as exc:
            logger.error("Claude API error %s: %s", exc.response.status_code, exc.response.text[:500])
            return {
                "success": False,
                "error": f"HTTP {exc.response.status_code}: {exc.response.text[:200]}",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }
        except httpx.ConnectError:
            return {
                "success": False,
                "error": "Cannot connect to Anthropic API",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }
        except httpx.TimeoutException:
            return {
                "success": False,
                "error": f"Request timed out after {ANTHROPIC_TIMEOUT}s",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }

    async def health_check(self) -> bool:
        """Check if the Anthropic API is reachable."""
        if not self.api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    f"{self.base_url}/v1/models",
                    headers=self._headers,
                )
                return resp.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            return False


claude_adapter = ClaudeAdapter()
