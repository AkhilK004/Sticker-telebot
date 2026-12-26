import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """In-memory limit per user. Replace with a shared store for several instances."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._hits: dict[int, deque[float]] = {}

    def try_acquire(self, user_id: int) -> bool:
        now = self._clock()
        hits = self._hits.setdefault(user_id, deque())
        while hits and now - hits[0] >= self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            return False
        hits.append(now)
        return True


class ExemptingLimiter:
    """Wraps a limiter so that chosen users are never limited."""

    def __init__(self, inner: SlidingWindowLimiter, exempt: frozenset[int]) -> None:
        self._inner = inner
        self._exempt = exempt

    def try_acquire(self, user_id: int) -> bool:
        return user_id in self._exempt or self._inner.try_acquire(user_id)
