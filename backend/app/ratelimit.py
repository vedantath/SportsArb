"""A small in-memory per-client sliding-window rate limiter.

State is per process, which is right for a single-instance deployment. For several
instances, put the limit at the proxy/CDN instead.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Callable


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._last_sweep = clock()

    def check(self, key: str) -> tuple[bool, float]:
        """Record one request for `key`. Returns (allowed, retry_after_seconds)."""
        if self.limit <= 0:
            return True, 0.0
        now = self._clock()
        self._sweep(now)
        q = self._hits.setdefault(key, deque())
        cutoff = now - self.window
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= self.limit:
            return False, max(0.0, q[0] + self.window - now)
        q.append(now)
        return True, 0.0

    def _sweep(self, now: float) -> None:
        """Drop idle clients so memory can't grow without bound."""
        if now - self._last_sweep < self.window:
            return
        self._last_sweep = now
        cutoff = now - self.window
        for k in [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]:
            del self._hits[k]
