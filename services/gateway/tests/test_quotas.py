"""
What it does:   Tests quotas.py: counting per provider and per app, the 90% switch, and the UTC day's log lines.
Concept:        A fake clock holds the current UTC time, so a test can jump past midnight.
Why this design: The reset and the log line are the behaviours that are easy to get wrong silently.
Inputs/Outputs: pytest, with caplog reading the `gateway.quota` logger.
Common pitfalls: Share is judged on the provider's total over all apps, because the limit belongs to its account.
"""

import logging
from datetime import UTC, datetime

from config import DailyLimits
from quotas import Quotas, Usage

LIMITS = {
    "groq": DailyLimits(requests=100, tokens=1000),
    "groq-whisper": DailyLimits(requests=100, audio_seconds=600),
    "cloudflare": DailyLimits(neurons=10_000),
}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 10, 23, 59, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def test_has_room_until_ninety_percent_of_any_limit():
    quotas = Quotas(LIMITS, now=Clock())
    assert quotas.has_room("groq")

    quotas.record("kids", "groq", Usage(requests=1, tokens=899))
    assert quotas.has_room("groq")

    quotas.record("kids", "groq", Usage(requests=1, tokens=1))  # 900 of 1000 tokens: 90%
    assert not quotas.has_room("groq")
    assert quotas.has_room("cloudflare")


def test_the_limit_is_per_provider_over_all_apps():
    quotas = Quotas(LIMITS, now=Clock())
    quotas.record("kids", "groq", Usage(requests=50))
    quotas.record("demo", "groq", Usage(requests=40))

    assert not quotas.has_room("groq")


def test_audio_seconds_and_neurons_are_limits_too():
    quotas = Quotas(LIMITS, now=Clock())
    quotas.record("kids", "groq-whisper", Usage(requests=1, audio_seconds=540))
    quotas.record("kids", "cloudflare", Usage(requests=1, neurons=8999))

    assert not quotas.has_room("groq-whisper")
    assert quotas.has_room("cloudflare")


def test_a_provider_without_limits_always_has_room():
    quotas = Quotas(LIMITS, now=Clock())
    quotas.record("kids", "unknown", Usage(requests=10**6))

    assert quotas.has_room("unknown")


def test_the_new_utc_day_writes_one_line_per_app_and_provider_and_starts_from_zero(caplog):
    clock = Clock()
    quotas = Quotas(LIMITS, now=clock)
    quotas.record("kids", "groq", Usage(requests=41, tokens=500))
    quotas.record("demo", "groq", Usage(requests=2, tokens=10))
    quotas.record("kids", "cloudflare", Usage(requests=1, neurons=250))

    clock.now = datetime(2026, 12, 11, 0, 0, 1, tzinfo=UTC)
    with caplog.at_level(logging.INFO, logger="gateway.quota"):
        quotas.roll_day_if_needed()

    lines = [record.getMessage() for record in caplog.records]
    assert lines == [
        "quota day=2026-12-10 app=demo provider=groq requests=2 tokens=10 audio_seconds=0 neurons=0 share=0.51",
        "quota day=2026-12-10 app=kids provider=cloudflare requests=1 tokens=0 audio_seconds=0 neurons=250 share=0.03",
        "quota day=2026-12-10 app=kids provider=groq requests=41 tokens=500 audio_seconds=0 neurons=0 share=0.51",
    ]
    assert quotas.has_room("groq")
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="gateway.quota"):
        quotas.roll_day_if_needed()  # the same day again writes nothing
    assert caplog.records == []


def test_recording_after_midnight_rolls_the_day_first(caplog):
    clock = Clock()
    quotas = Quotas(LIMITS, now=clock)
    quotas.record("kids", "groq", Usage(requests=95))
    clock.now = datetime(2026, 12, 11, 0, 0, 5, tzinfo=UTC)

    with caplog.at_level(logging.INFO, logger="gateway.quota"):
        quotas.record("kids", "groq", Usage(requests=1))

    assert "day=2026-12-10" in caplog.records[0].getMessage()
    assert quotas.has_room("groq")  # only today's one request counts


def test_seconds_until_reset_counts_to_the_next_utc_midnight():
    assert Quotas(LIMITS, now=Clock()).seconds_until_reset() == 60


def test_write_log_on_shutdown_writes_the_current_day(caplog):
    quotas = Quotas(LIMITS, now=Clock())
    quotas.record("kids", "groq", Usage(requests=1))

    with caplog.at_level(logging.INFO, logger="gateway.quota"):
        quotas.write_log()

    assert len(caplog.records) == 1
