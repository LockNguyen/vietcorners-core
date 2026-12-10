"""
What it does:   Tests limits.py: the per-user sliding window.
Concept:        A fake clock moves time, so no test sleeps.
Why this design: The window is the whole feature; these tests pin down "slides" and "per user, per route".
Inputs/Outputs: pytest.
Common pitfalls: A refused request must not be counted, or retrying clients would never get back in.
"""

from limits import RateLimiter


class Clock:
    def __init__(self):
        self.seconds = 1000.0

    def __call__(self) -> float:
        return self.seconds


def test_refuses_over_the_limit_then_allows_again_as_the_window_slides():
    clock = Clock()
    limiter = RateLimiter(max_requests=2, window_seconds=60, now=clock)

    assert limiter.allow("llm", "kids", "ann")
    clock.seconds += 30
    assert limiter.allow("llm", "kids", "ann")
    assert not limiter.allow("llm", "kids", "ann")

    clock.seconds += 31  # the first request is now 61 s old
    assert limiter.allow("llm", "kids", "ann")
    assert not limiter.allow("llm", "kids", "ann")


def test_a_refused_request_is_not_counted():
    clock = Clock()
    limiter = RateLimiter(max_requests=1, window_seconds=60, now=clock)
    limiter.allow("llm", "kids", "ann")

    clock.seconds += 30
    assert not limiter.allow("llm", "kids", "ann")
    clock.seconds += 31  # 61 s after the one counted request, only 31 s after the refused one
    assert limiter.allow("llm", "kids", "ann")


def test_another_user_another_route_or_another_app_is_not_affected():
    limiter = RateLimiter(max_requests=1, window_seconds=60, now=Clock())
    assert limiter.allow("llm", "kids", "ann")

    assert limiter.allow("llm", "kids", "ben")
    assert limiter.allow("stt", "kids", "ann")
    assert limiter.allow("llm", "demo", "ann")
