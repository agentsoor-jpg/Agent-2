"""Provider manager — routes LLM requests to the best available provider with fallback."""

import os
import time
import logging
from typing import Any

from reasoning.claude_adapter import ClaudeAdapter
from reasoning.gemini_adapter import GeminiAdapter

logger = logging.getLogger(__name__)

DEFAULT_PROVIDER = os.getenv("DEFAULT_LLM_PROVIDER", "claude")
FALLBACK_ORDER = os.getenv("LLM_FALLBACK_ORDER", "claude,gemini").split(",")


class ProviderManager:
    """Manages multiple LLM providers with automatic fallback."""

    def __init__(self) -> None:
        self._providers: dict[str, Any] = {}
        self._health: dict[str, bool] = {}
        self._init_providers()

    def _init_providers(self) -> None:
        """Initialize all configured providers."""
        if os.getenv("ANTHROPIC_API_KEY"):
            self._providers["claude"] = ClaudeAdapter()
            logger.info("Provider 'claude' initialized")
        if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            self._providers["gemini"] = GeminiAdapter()
            logger.info("Provider 'gemini' initialized")

    @property
    def available_providers(self) -> list[str]:
        """Return list of available provider names."""
        return list(self._providers.keys())

    def get_provider(self, name: str | None = None) -> Any | None:
        """Get a specific provider or the default one."""
        if name and name in self._providers:
            return self._providers[name]
        for pname in FALLBACK_ORDER:
            if pname in self._providers:
                return self._providers[pname]
        return None

    async def complete(
        self,
        prompt: str,
        system: str = "",
        provider: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.7,
    ) -> dict[str, Any]:
        """Send a completion request with automatic fallback across providers.

        Tries the requested provider first, then falls back through the
        configured order. Returns the first successful response or the last
        error if all providers fail.
        """
        order = [provider] if provider else []
        order.extend(p for p in FALLBACK_ORDER if p not in order)
        order.extend(p for p in self._providers if p not in order)

        last_error: dict[str, Any] = {"success": False, "error": "No providers configured", "content": ""}

        for pname in order:
            p = self._providers.get(pname)
            if p is None:
                continue
            start = time.time()
            try:
                result = await p.complete(
                    prompt=prompt,
                    system=system,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                if result.get("success"):
                    result["provider"] = pname
                    logger.info("Provider '%s' succeeded in %.3fs", pname, time.time() - start)
                    return result
                last_error = result
                last_error["provider"] = pname
                logger.warning("Provider '%s' failed: %s", pname, result.get("error", "unknown"))
            except Exception as exc:
                last_error = {
                    "success": False,
                    "error": f"Provider '{pname}' raised: {exc}",
                    "content": "",
                    "provider": pname,
                }
                logger.exception("Provider '%s' raised exception", pname)

        return last_error

    async def health_check_all(self) -> dict[str, bool]:
        """Check health of all providers."""
        results = {}
        for name, p in self._providers.items():
            try:
                results[name] = await p.health_check()
            except Exception:
                results[name] = False
        self._health = results
        return results


provider_manager = ProviderManager()
