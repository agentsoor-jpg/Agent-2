"""
Shared Utilities — common helper functions used across the orchestrator,
agents, and memory subsystems.

These functions are intentionally dependency-free (stdlib only) so they can
be imported from any module without side effects.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union


# ── ID Generation ─────────────────────────────────────────────────────────────

def generate_id(prefix: str = "") -> str:
    """Generate a unique identifier.

    Args:
        prefix: Optional prefix prepended to the UUID (e.g. 'wf', 'task').

    Returns:
        A UUID string, optionally prefixed with ``prefix-``.

    Examples:
        >>> generate_id()
        'a1b2c3d4-...'
        >>> generate_id('wf')
        'wf-a1b2c3d4-...'
    """
    uid = str(uuid.uuid4())
    return f"{prefix}-{uid}" if prefix else uid


def generate_short_id(length: int = 8) -> str:
    """Generate a short, URL-safe ID using the first ``length`` hex chars of a UUID4."""
    return uuid.uuid4().hex[:length]


def hash_id(content: str) -> str:
    """Deterministic ID from content (MD5 hex digest, first 16 chars)."""
    return hashlib.md5(content.encode("utf-8")).hexdigest()[:16]


# ── Timestamps ────────────────────────────────────────────────────────────────

def timestamp_utc() -> str:
    """Return the current UTC time as an ISO-8601 string.

    Example: ``2024-01-15T14:30:00.123456+00:00``
    """
    return datetime.now(timezone.utc).isoformat()


def timestamp_unix() -> float:
    """Return the current UTC time as a Unix timestamp (seconds since epoch)."""
    return time.time()


def parse_timestamp(ts: str) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into a ``datetime`` object.

    Returns ``None`` if the string cannot be parsed.
    """
    try:
        return datetime.fromisoformat(ts)
    except (ValueError, TypeError):
        return None


def format_duration(seconds: float) -> str:
    """Format a duration in seconds into a human-readable string.

    Examples:
        >>> format_duration(0.5)
        '0.50s'
        >>> format_duration(65)
        '1m 5s'
        >>> format_duration(3661)
        '1h 1m 1s'
    """
    if seconds < 1:
        return f"{seconds:.2f}s"
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours = minutes // 60
    mins = minutes % 60
    return f"{hours}h {mins}m {secs}s"


# ── JSON Helpers ──────────────────────────────────────────────────────────────

def safe_json_loads(
    raw: Union[str, bytes, None],
    default: Any = None,
) -> Any:
    """Safely parse a JSON string/bytes, returning ``default`` on failure.

    Args:
        raw: The JSON string or bytes to parse.
        default: Value to return if parsing fails (default: ``None``).

    Returns:
        The parsed Python object, or ``default`` if parsing fails.

    Examples:
        >>> safe_json_loads('{"a": 1}')
        {'a': 1}
        >>> safe_json_loads('not json', default={})
        {}
    """
    if raw is None:
        return default
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except (UnicodeDecodeError, AttributeError):
            return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


def safe_json_dumps(obj: Any, default: str = "{}") -> str:
    """Safely serialise an object to a JSON string, returning ``default`` on failure."""
    try:
        return json.dumps(obj, default=str, ensure_ascii=False)
    except (TypeError, ValueError):
        return default


# ── Dict Helpers ──────────────────────────────────────────────────────────────

def merge_dicts(
    base: Dict[str, Any],
    *overrides: Dict[str, Any],
    deep: bool = False,
) -> Dict[str, Any]:
    """Merge one or more dictionaries into ``base``.

    Args:
        base: The base dictionary (not mutated; a copy is returned).
        *overrides: Dictionaries whose keys override ``base``.
        deep: If ``True``, recursively merge nested dicts instead of replacing.

    Returns:
        A new merged dictionary.

    Examples:
        >>> merge_dicts({"a": 1}, {"b": 2})
        {'a': 1, 'b': 2}
        >>> merge_dicts({"a": {"x": 1}}, {"a": {"y": 2}}, deep=True)
        {'a': {'x': 1, 'y': 2}}
    """
    result = dict(base)
    for override in overrides:
        if not override:
            continue
        if deep:
            for key, value in override.items():
                if (
                    key in result
                    and isinstance(result[key], dict)
                    and isinstance(value, dict)
                ):
                    result[key] = merge_dicts(result[key], value, deep=True)
                else:
                    result[key] = value
        else:
            result.update(override)
    return result


def deep_get(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """Get a nested value from a dict using dot-notation.

    Example:
        >>> deep_get({"a": {"b": {"c": 42}}}, "a.b.c")
        42
    """
    keys = path.split(".")
    current: Any = data
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return default
    return current


def deep_set(data: Dict[str, Any], path: str, value: Any) -> None:
    """Set a nested value in a dict using dot-notation.

    Example:
        >>> d = {}
        >>> deep_set(d, "a.b.c", 42)
        >>> d
        {'a': {'b': {'c': 42}}}
    """
    keys = path.split(".")
    current = data
    for key in keys[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


# ── Text Helpers ──────────────────────────────────────────────────────────────

def truncate_text(
    text: str,
    max_length: int = 500,
    suffix: str = "...",
) -> str:
    """Truncate text to ``max_length`` characters, appending ``suffix`` if truncated.

    Args:
        text: The input string.
        max_length: Maximum number of characters to keep (excluding suffix).
        suffix: String to append when truncation occurs.

    Examples:
        >>> truncate_text("hello world", 5)
        'hello...'
        >>> truncate_text("short", 100)
        'short'
    """
    if len(text) <= max_length:
        return text
    return text[:max_length] + suffix


def truncate_words(text: str, max_words: int = 100, suffix: str = "...") -> str:
    """Truncate text to at most ``max_words`` words."""
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + suffix


def count_tokens_approx(text: str) -> int:
    """Approximate token count (~4 chars per token for English text)."""
    return max(1, len(text) // 4)


def slugify(text: str) -> str:
    """Convert text to a URL-safe slug.

    Example:
        >>> slugify("Hello, World!")
        'hello-world'
    """
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = text.strip("-")
    return text


def extract_keywords(text: str, min_length: int = 3, max_keywords: int = 20) -> List[str]:
    """Extract unique keywords (lowercased words of ``min_length``+ chars)."""
    words = re.findall(r"\b\w+\b", text.lower())
    seen: List[str] = []
    for w in words:
        if len(w) >= min_length and w not in seen:
            seen.append(w)
            if len(seen) >= max_keywords:
                break
    return seen


__all__ = [
    "generate_id",
    "generate_short_id",
    "hash_id",
    "timestamp_utc",
    "timestamp_unix",
    "parse_timestamp",
    "format_duration",
    "safe_json_loads",
    "safe_json_dumps",
    "merge_dicts",
    "deep_get",
    "deep_set",
    "truncate_text",
    "truncate_words",
    "count_tokens_approx",
    "slugify",
    "extract_keywords",
]
