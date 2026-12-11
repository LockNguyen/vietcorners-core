"""
What it does:   Tests llm.py: opening a chat stream, reading pieces, counting tokens and Neurons, and failing over.
Concept:        A `FakeWorld` answers for Groq and Workers AI behind a MockTransport; the real pool and quotas run.
Why this design: The first-piece rule ("start once") and the counting are what the gateway adds on top of a
                forward, so both are tested end to end, apart from HTTP routes.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: A provider that answers 200 and then nothing must be skipped BEFORE streaming starts.
"""

import httpx
import pytest

from config import DEFAULT_DAILY_LIMITS
from fakes import CLOUDFLARE_HOST, GROQ_HOST, GROQ_KEY, FakeWorld, chat_stream_body, make_settings
from llm import StreamInterrupted, open_chat
from providers import AllProvidersFailed, ProviderPool, chat_providers
from quotas import Quotas
from schemas import LlmRequest, Message

REQUEST = LlmRequest(messages=[Message(role="user", content="a" * 40)], max_tokens=50)


def build(world: FakeWorld):
    quotas = Quotas(DEFAULT_DAILY_LIMITS)
    pool = ProviderPool(
        chat_providers(make_settings()), quotas.has_room, deadline_seconds=8, provider_timeout_seconds=4
    )
    client = httpx.AsyncClient(transport=world.transport())
    return pool, client, quotas


async def read_all(chat) -> list[str]:
    return [piece async for piece in chat.pieces]


async def test_streams_the_pieces_and_names_the_provider():
    world = FakeWorld()
    pool, client, quotas = build(world)

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)

    assert chat.provider_name == "groq"
    assert await read_all(chat) == ["Hel", "lo"]
    sent = world.requests_to(GROQ_HOST)[0]
    assert sent.headers["authorization"] == f"Bearer {GROQ_KEY}"
    assert b'"include_usage":true' in sent.content.replace(b" ", b"")
    assert b"enable_thinking" not in sent.content  # Groq gets no Workers AI fields
    await client.aclose()


async def test_counts_the_providers_own_usage_after_the_stream_ends():
    world = FakeWorld(groq_usage=(1000, 200))
    pool, client, quotas = build(world)

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)
    await read_all(chat)

    usage = quotas._used[("kids", "groq")]
    assert (usage.requests, usage.tokens) == (1, 1200)
    await client.aclose()


async def test_estimates_tokens_from_characters_when_the_provider_sends_no_usage():
    world = FakeWorld(groq_usage=None, groq_pieces=["a" * 20])
    pool, client, quotas = build(world)

    await read_all(await open_chat(pool, client, quotas, "kids", REQUEST))

    assert quotas._used[("kids", "groq")].tokens == 10 + 5  # 40 chars in, 20 chars out, 4 chars a token
    await client.aclose()


async def test_workers_ai_usage_is_counted_in_neurons():
    world = FakeWorld(groq_status=500)
    settings = make_settings(groq_chat_models=("", ""))
    quotas = Quotas(DEFAULT_DAILY_LIMITS)
    pool = ProviderPool(chat_providers(settings), quotas.has_room, deadline_seconds=8, provider_timeout_seconds=4)
    client = httpx.AsyncClient(transport=world.transport())

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)
    await read_all(chat)

    assert chat.provider_name == "cloudflare"
    neurons = quotas._used[("kids", "cloudflare")].neurons
    assert neurons == pytest.approx((20 * 4119 + 10 * 34868) / 1_000_000)  # the fake reports 20 in, 10 out
    sent = world.requests_to(CLOUDFLARE_HOST)[0]
    assert b'"chat_template_kwargs":{"enable_thinking":false}' in sent.content.replace(b" ", b"")
    await client.aclose()


async def test_a_busy_first_provider_hands_over_to_the_next_before_streaming():
    world = FakeWorld(groq_status=429)
    pool, client, quotas = build(world)

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)

    assert chat.provider_name == "cloudflare"  # both Groq models share the fake's 429
    assert len(world.requests_to(GROQ_HOST)) == 2
    await client.aclose()


async def test_a_200_with_no_text_counts_as_busy():
    world = FakeWorld(groq_pieces=[], cloudflare_pieces=["ok"])
    pool, client, quotas = build(world)

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)

    assert chat.provider_name == "cloudflare"
    assert len(world.requests_to(CLOUDFLARE_HOST)) == 1
    await client.aclose()


async def test_everything_busy_raises_before_any_streaming():
    world = FakeWorld(groq_status=429, cloudflare_status=503)
    pool, client, quotas = build(world)

    with pytest.raises(AllProvidersFailed):
        await open_chat(pool, client, quotas, "kids", REQUEST)
    await client.aclose()


async def test_a_stream_that_breaks_midway_ends_with_interrupted_and_rests_the_provider():
    class BrokenAfterFirstPiece(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield chat_stream_body(["Hel"], usage=None).split("\n\n")[0].encode() + b"\n\n"
            raise httpx.ReadError("connection lost")

    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, stream=BrokenAfterFirstPiece())
    )
    quotas = Quotas(DEFAULT_DAILY_LIMITS)
    pool = ProviderPool(chat_providers(make_settings()), quotas.has_room, deadline_seconds=8, provider_timeout_seconds=4)
    client = httpx.AsyncClient(transport=transport)

    chat = await open_chat(pool, client, quotas, "kids", REQUEST)
    pieces = chat.pieces
    assert await anext(pieces) == "Hel"
    with pytest.raises(StreamInterrupted):
        await anext(pieces)

    assert pool._resting_until["groq"] > 0
    assert quotas._used[("kids", "groq")].requests == 1  # the cut-off stream is still counted
    await client.aclose()
