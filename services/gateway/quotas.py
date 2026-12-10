"""
What it does:   Counts each provider's use of its free daily limits (requests, tokens, audio seconds, Neurons),
                says whether a provider still has room, and writes one log line per app and provider at the
                UTC day's end.
Concept:        The limits belong to the provider's account, so room is judged on the provider's total over all
                apps. The per-app counts exist only for the daily log line.
Why this design: Knowing the limits ahead lets the pool switch provider at QUOTA_SAFETY_SHARE of any limit, before
                the provider answers 429. Counts live in memory: a restart starts the day from zero, and the pool
                still rests a provider that answers 429, so the cost is a few refused calls.
                The clock is a parameter so tests can move to the next day.
Inputs/Outputs: `record(app, quota, usage)` after a call; `has_room(quota)` before one; `roll_day_if_needed()` at
                midnight UTC (`reset_every_midnight` calls it); `write_log()` when the service stops. Log line:
                `quota day=2026-12-10 app=kids provider=groq requests=41 tokens=18230 audio_seconds=0
                neurons=0 share=0.09`, where `share` is the provider's total over all apps.
Common pitfalls:
  - Counting what the client claims. Record the provider's own numbers (its `usage`, its audio duration).
  - Resetting at local midnight. Groq and Cloudflare both reset at 00:00 UTC.
"""

import asyncio
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from config import QUOTA_SAFETY_SHARE, DailyLimits

logger = logging.getLogger("gateway.quota")


@dataclass
class Usage:
    requests: int = 0
    tokens: int = 0
    audio_seconds: float = 0.0
    neurons: float = 0.0

    def add(self, other: "Usage") -> None:
        self.requests += other.requests
        self.tokens += other.tokens
        self.audio_seconds += other.audio_seconds
        self.neurons += other.neurons


def utc_now() -> datetime:
    return datetime.now(UTC)


def share_of_limits(usage: Usage, limits: DailyLimits) -> float:
    """The largest fraction used of any limit that applies (0.0 when none applies)."""
    fractions = [
        used / limit
        for used, limit in (
            (usage.requests, limits.requests),
            (usage.tokens, limits.tokens),
            (usage.audio_seconds, limits.audio_seconds),
            (usage.neurons, limits.neurons),
        )
        if limit
    ]
    return max(fractions, default=0.0)


class Quotas:
    def __init__(self, daily_limits: Mapping[str, DailyLimits], now: Callable[[], datetime] = utc_now):
        self._daily_limits = daily_limits
        self._now = now
        self._day = now().date()
        self._used: dict[tuple[str, str], Usage] = {}  # (app, quota name) -> usage today

    def record(self, app: str, quota: str, usage: Usage) -> None:
        self.roll_day_if_needed()
        self._used.setdefault((app, quota), Usage()).add(usage)

    def has_room(self, quota: str) -> bool:
        return self._share(quota) < QUOTA_SAFETY_SHARE

    def roll_day_if_needed(self) -> None:
        if self._now().date() == self._day:
            return
        self.write_log()
        self._used = {}
        self._day = self._now().date()

    def seconds_until_reset(self) -> float:
        tomorrow = datetime.combine(self._now().date() + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        return (tomorrow - self._now()).total_seconds()

    def write_log(self) -> None:
        """One line per app and provider that was used on the current day."""
        for (app, quota), usage in sorted(self._used.items()):
            logger.info(
                "quota day=%s app=%s provider=%s requests=%d tokens=%d audio_seconds=%.0f neurons=%.0f share=%.2f",
                self._day,
                app,
                quota,
                usage.requests,
                usage.tokens,
                usage.audio_seconds,
                usage.neurons,
                self._share(quota),
            )

    def _share(self, quota: str) -> float:
        total = Usage()
        for (_, used_quota), usage in self._used.items():
            if used_quota == quota:
                total.add(usage)
        return share_of_limits(total, self._daily_limits.get(quota, DailyLimits()))


async def reset_every_midnight(quotas: Quotas) -> None:
    """Runs for the life of the service, so the day's lines are written even when nobody calls after midnight."""
    while True:
        await asyncio.sleep(quotas.seconds_until_reset())
        quotas.roll_day_if_needed()
