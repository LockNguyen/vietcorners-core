"""
What it does:   Tests providers.py: the order of preference, resting and doubling, forgiveness, dropping broken
                providers, the deadline, the quota skip, and how HTTP failures are sorted.
Concept:        Fake attempts and a fake clock stand in for the network and for waiting.
Why this design: The rotation rules are the heart of the gateway and are cheap to test without any network.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: A timeout is busy (rest), a wrong model id is broken (drop). Mixing them up is the classic bug.
"""

import asyncio

import httpx
import pytest

from config import NeuronPrice
from providers import (
    AllProvidersFailed,
    Provider,
    ProviderBroken,
    ProviderBusy,
    ProviderPool,
    chat_providers,
    send_to_provider,
    stt_providers,
)
from fakes import make_settings

FIRST = Provider("first", "first", "https://a.test", "key", "model-a")
SECOND = Provider("second", "second", "https://b.test", "key", "model-b")


class Clock:
    def __init__(self):
        self.seconds = 1000.0

    def __call__(self) -> float:
        return self.seconds


class Script:
    """An attempt that answers from a script per provider name: a value is returned, an exception is raised."""

    def __init__(self, **by_name):
        self.by_name = {name: list(steps) for name, steps in by_name.items()}
        self.asked: list[str] = []

    async def __call__(self, provider: Provider) -> str:
        self.asked.append(provider.name)
        step = self.by_name[provider.name].pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def make_pool(clock: Clock, providers=(FIRST, SECOND), has_room=lambda quota: True, **changes) -> ProviderPool:
    settings = dict(
        deadline_seconds=8, provider_timeout_seconds=4, cooldown_seconds=60, max_cooldown_seconds=900
    )
    settings.update(changes)
    return ProviderPool(list(providers), has_room, now=clock, **settings)


async def test_asks_providers_in_order_and_names_the_one_that_answered():
    attempt = Script(first=["from first"], second=["from second"])

    reply, provider = await make_pool(Clock()).ask(attempt)

    assert (reply, provider.name) == ("from first", "first")
    assert attempt.asked == ["first"]


async def test_a_busy_provider_rests_and_the_next_answers_at_once():
    clock = Clock()
    pool = make_pool(clock)
    attempt = Script(first=[ProviderBusy("HTTP 429"), "from first"], second=["a", "b"])

    reply, _ = await pool.ask(attempt)
    assert reply == "a"

    clock.seconds += 30  # still resting
    reply, _ = await pool.ask(attempt)
    assert reply == "b"
    assert attempt.asked == ["first", "second", "second"]

    clock.seconds += 31  # 61 s after the failure: first may be asked again
    attempt.by_name["second"] = ["unused"]
    reply, provider = await pool.ask(attempt)
    assert (reply, provider.name) == ("from first", "first")


async def test_the_rest_doubles_with_each_failure_in_a_row_up_to_a_maximum():
    clock = Clock()
    pool = make_pool(clock, providers=[FIRST], max_cooldown_seconds=200)
    attempt = Script(first=[ProviderBusy("x")] * 4 + ["ok"])

    rests = []
    for _ in range(4):
        with pytest.raises(AllProvidersFailed):
            await pool.ask(attempt)
        rests.append(pool._resting_until["first"] - clock.seconds)
        clock.seconds += rests[-1]

    assert rests == [60, 120, 200, 200]


async def test_one_success_forgives_earlier_failures():
    clock = Clock()
    pool = make_pool(clock, providers=[FIRST])
    attempt = Script(first=[ProviderBusy("x"), "ok", ProviderBusy("y")])

    with pytest.raises(AllProvidersFailed):
        await pool.ask(attempt)
    clock.seconds += 61
    await pool.ask(attempt)
    with pytest.raises(AllProvidersFailed):
        await pool.ask(attempt)

    assert pool._resting_until["first"] - clock.seconds == 60  # not 120


async def test_a_broken_provider_is_dropped_until_restart():
    clock = Clock()
    pool = make_pool(clock)
    attempt = Script(first=[ProviderBroken("HTTP 404")], second=["a", "b"])

    await pool.ask(attempt)
    clock.seconds += 10_000
    await pool.ask(attempt)

    assert attempt.asked == ["first", "second", "second"]


async def test_all_failing_raises_with_every_reason():
    attempt = Script(first=[ProviderBusy("HTTP 429")], second=[ProviderBroken("HTTP 401")])

    with pytest.raises(AllProvidersFailed) as failed:
        await make_pool(Clock()).ask(attempt)

    assert failed.value.reasons == ["first: HTTP 429", "second: HTTP 401"]
    assert failed.value.status_code == 503


async def test_no_providers_at_all_is_a_temporary_failure_that_says_why():
    with pytest.raises(AllProvidersFailed) as failed:
        await make_pool(Clock(), providers=[]).ask(Script())

    assert failed.value.reasons == ["no provider has a key: set them in .env"]


async def test_a_dropped_provider_is_named_in_the_reasons():
    clock = Clock()
    pool = make_pool(clock)
    await pool.ask(Script(first=[ProviderBroken("HTTP 401")], second=["a"]))

    with pytest.raises(AllProvidersFailed) as failed:
        await pool.ask(Script(second=[ProviderBusy("HTTP 429")]))

    assert failed.value.reasons == ["first: broken until restart", "second: HTTP 429"]


async def test_a_provider_that_runs_out_its_share_is_named_as_timed_out():
    async def hangs(provider: Provider) -> str:
        await asyncio.sleep(1)
        return "too late"

    with pytest.raises(AllProvidersFailed) as failed:
        await make_pool(Clock(), providers=(FIRST,), provider_timeout_seconds=0.01).ask(hangs)

    assert failed.value.reasons == ["first: timed out"]


async def test_the_deadline_stops_the_rotation():
    clock = Clock()
    pool = make_pool(clock, deadline_seconds=5)

    async def slow_then_busy(provider: Provider) -> str:
        clock.seconds += 5  # the whole budget is gone
        raise ProviderBusy("slow")

    with pytest.raises(AllProvidersFailed) as failed:
        await pool.ask(slow_then_busy)

    assert failed.value.reasons == ["first: slow", "out of time"]


async def test_a_provider_that_hangs_is_cut_off_at_its_share_and_the_next_one_answers():
    pool = make_pool(Clock(), provider_timeout_seconds=0.05)

    async def hang_then_answer(provider: Provider) -> str:
        if provider.name == "first":
            await asyncio.sleep(10)
        return "from second"

    reply, provider = await pool.ask(hang_then_answer)

    assert (reply, provider.name) == ("from second", "second")
    assert pool._resting_until["first"] > 0  # a timeout rests the provider, it does not drop it
    assert "first" not in pool._disabled


async def test_a_provider_without_quota_room_is_skipped_without_being_asked():
    attempt = Script(first=["never"], second=["from second"])
    pool = make_pool(Clock(), has_room=lambda quota: quota != "first")

    reply, provider = await pool.ask(attempt)

    assert (reply, provider.name) == ("from second", "second")
    assert attempt.asked == ["second"]


async def test_a_bug_in_the_attempt_is_not_hidden_as_a_provider_problem():
    async def buggy(provider: Provider) -> str:
        raise KeyError("our bug")

    with pytest.raises(KeyError):
        await make_pool(Clock()).ask(buggy)


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_busy_http_statuses(status):
    with pytest.raises(ProviderBusy):
        await send_with_status(status)


@pytest.mark.parametrize("status", [400, 401, 403, 404])
async def test_broken_http_statuses(status):
    with pytest.raises(ProviderBroken):
        await send_with_status(status)


async def test_a_network_error_is_busy():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    async with httpx.AsyncClient(transport=httpx.MockTransport(refuse)) as client:
        with pytest.raises(ProviderBusy):
            await send_to_provider(client, client.build_request("GET", "https://x.test"), stream=False)


async def test_a_success_is_returned():
    response = await send_with_status(200)
    assert response.status_code == 200


async def send_with_status(status: int) -> httpx.Response:
    transport = httpx.MockTransport(lambda request: httpx.Response(status))
    async with httpx.AsyncClient(transport=transport) as client:
        return await send_to_provider(client, client.build_request("GET", "https://x.test"), stream=True)


def test_chat_providers_are_groq_then_groq_2_then_cloudflare_with_the_neuron_price():
    providers = chat_providers(make_settings())

    assert [(p.name, p.quota) for p in providers] == [("groq", "groq"), ("groq-2", "groq-2"), ("cloudflare", "cloudflare")]
    assert providers[2].neuron_price == NeuronPrice(4119, 34868)
    assert providers[0].neuron_price is None


def test_a_provider_without_key_or_model_is_skipped():
    settings = make_settings(groq_chat_models=("groq-model-1", ""), cloudflare_api_token="")

    assert [p.name for p in chat_providers(settings)] == ["groq"]
    assert [p.name for p in stt_providers(make_settings(groq_api_key=""))] == ["cloudflare"]


def test_stt_providers_are_groq_whisper_then_cloudflare_whisper():
    providers = stt_providers(make_settings())

    assert [(p.name, p.quota) for p in providers] == [("groq", "groq-whisper"), ("cloudflare", "cloudflare")]
