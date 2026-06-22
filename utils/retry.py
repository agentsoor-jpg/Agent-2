"""Simple retry decorator (no external dependency)."""
import time
import functools
from loguru import logger


def retry(retries=3, backoff=1.0, allowed_exceptions=(Exception,)):
    def deco(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, retries + 1):
                try:
                    return f(*args, **kwargs)
                except allowed_exceptions as e:
                    last_exc = e
                    logger.warning(f"Attempt {attempt}/{retries} failed: {e}")
                    if attempt == retries:
                        logger.error("All retries failed")
                        raise
                    time.sleep(backoff * attempt)
            raise last_exc
        return wrapper
    return deco
