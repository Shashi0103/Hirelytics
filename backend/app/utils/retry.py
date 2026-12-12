"""Retry and backoff utilities for external API calls (Adzuna & Gemini)."""

import asyncio
import logging
import random
import time
from typing import Awaitable, Callable, Tuple, Type, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryExhaustedError(RuntimeError):
    """Raised when all retry attempts for an operation fail."""


def retry_sync(
    fn: Callable[[], T],
    max_attempts: int = 3,
    base_delay: float = 0.75,
    max_delay: float = 6.0,
    retryable_exceptions: Tuple[Type[BaseException], ...] = (Exception,),
    operation_name: str = "operation",
) -> T:
    """Execute a synchronous callable with limited exponential backoff and jitter."""
    last_exc: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except retryable_exceptions as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + random.uniform(0.0, 0.25)
            logger.warning(
                "%s failed on attempt %d/%d (%s). Retrying in %.2fs.",
                operation_name,
                attempt,
                max_attempts,
                exc,
                delay,
            )
            time.sleep(delay)
    raise RetryExhaustedError(f"{operation_name} failed after {max_attempts} attempts: {last_exc}") from last_exc


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    max_attempts: int = 3,
    base_delay: float = 0.75,
    max_delay: float = 6.0,
    retryable_exceptions: Tuple[Type[BaseException], ...] = (Exception,),
    operation_name: str = "async_operation",
) -> T:
    """Execute an async callable with limited exponential backoff and jitter."""
    last_exc: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await fn()
        except retryable_exceptions as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + random.uniform(0.0, 0.25)
            logger.warning(
                "%s failed on attempt %d/%d (%s). Retrying in %.2fs.",
                operation_name,
                attempt,
                max_attempts,
                exc,
                delay,
            )
            await asyncio.sleep(delay)
    raise RetryExhaustedError(f"{operation_name} failed after {max_attempts} attempts: {last_exc}") from last_exc
