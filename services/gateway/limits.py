"""
What it does:   Allows each user a fixed number of requests per route in any 60 seconds.
Concept:        A sliding window: remember when each user's recent requests happened, forget the old ones, and
                refuse when the window is full.
Why this design: One person (or one stuck loop in the client) must not use up the whole day's free quota that
                every kid shares. The window is in memory because a restart only lets people start fresh.
                The clock is a parameter so tests move time without sleeping.
Inputs/Outputs: `allow(route, app, user_id)` -> True and the request is counted, or False and it is not.
Common pitfalls:
  - A refused request is not counted, or a client that keeps retrying would never get back in.
  - Users who never return keep one empty entry each. That is a few bytes per invited account, so there is no cleanup.
"""

import time
from collections import deque
from collections.abc import Callable

from config import RATE_LIMIT_WINDOW_SECONDS, USER_REQUESTS_PER_MINUTE


class RateLimiter:
    def __init__(
        self,
        max_requests: int = USER_REQUESTS_PER_MINUTE,
        window_seconds: float = RATE_LIMIT_WINDOW_SECONDS,
        now: Callable[[], float] = time.monotonic,
    ):
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._now = now
        self._recent: dict[tuple[str, str, str], deque[float]] = {}

    def allow(self, route: str, app: str, user_id: str) -> bool:
        times = self._recent.setdefault((route, app, user_id), deque())
        window_start = self._now() - self._window_seconds
        while times and times[0] <= window_start:
            times.popleft()
        if len(times) >= self._max_requests:
            return False
        times.append(self._now())
        return True
