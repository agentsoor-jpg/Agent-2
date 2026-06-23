"""Gemini (Google) adapter — real API calls via httpx with retry and fallback."""

import os
import time
import logging
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GEMINI_TIMEOUT = float(os.getenv("GEMINI_TIMEOUT", "120"))
MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS", "4096"))


class GeminiAdapter:
    """Adapter for Google Gemini API with structured output support."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.api_key = api_key or GEMINI_API_KEY
        self.model = model or GEMINI_MODEL
        self.base_url = base_url or GEMINI_BASE_URL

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
        """Send a completion request to Gemini. Returns structured response."""
        if not self.api_key:
            return {
                "success": False,
                "error": "GEMINI_API_KEY not set",
                "content": "",
            }

        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens or MAX_TOKENS,
                "temperature": temperature,
            },
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}

        url = f"{self.base_url}/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=GEMINI_TIMEOUT) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                duration = round(time.time() - start, 3)
                content = ""
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    content = "".join(p.get("text", "") for p in parts)
                return {
                    "success": True,
                    "content": content,
                    "model": self.model,
                    "usage": data.get("usageMetadata", {}),
                    "duration_s": duration,
                    "finish_reason": candidates[0].get("finishReason", "") if candidates else "",
                }
        except httpx.HTTPStatusError as exc:
            logger.error("Gemini API error %s: %s", exc.response.status_code, exc.response.text[:500])
            return {
                "success": False,
                "error": f"HTTP {exc.response.status_code}: {exc.response.text[:200]}",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }
        except httpx.ConnectError:
            return {
                "success": False,
                "error": "Cannot connect to Google Gemini API",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }
        except httpx.TimeoutException:
            return {
                "success": False,
                "error": f"Request timed out after {GEMINI_TIMEOUT}s",
                "content": "",
                "duration_s": round(time.time() - start, 3),
            }

    async def health_check(self) -> bool:
        """Check if the Gemini API is reachable."""
        if not self.api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    f"{self.base_url}/v1beta/models?key={self.api_key}"
                )
                return resp.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            return False


gemini_adapter = GeminiAdapter()
