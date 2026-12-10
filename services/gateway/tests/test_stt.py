"""
What it does:   Tests stt.py: Groq Whisper first, Workers AI Whisper while Groq rests, and the audio seconds counted.
Concept:        A `FakeWorld` answers both Whisper APIs in the shapes their docs show.
Why this design: The two request shapes differ (multipart vs base64 JSON), so each is checked on what was sent.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: The Workers AI shapes are unverified against the live API (see stt.py), so these tests only
                prove the code matches the shape it was written against.
"""

import base64

import httpx
import pytest

from config import DEFAULT_DAILY_LIMITS
from errors import BadInput
from fakes import CLOUDFLARE_HOST, GROQ_HOST, FakeWorld, make_settings
from providers import AllProvidersFailed, ProviderPool, stt_providers
from quotas import Quotas
from stt import file_extension, transcribe


def build(world: FakeWorld):
    quotas = Quotas(DEFAULT_DAILY_LIMITS)
    pool = ProviderPool(stt_providers(make_settings()), quotas.has_room, deadline_seconds=10, provider_timeout_seconds=6)
    return pool, httpx.AsyncClient(transport=world.transport()), quotas


async def test_groq_transcribes_and_its_duration_is_counted():
    world = FakeWorld()
    pool, client, quotas = build(world)

    result = await transcribe(pool, client, quotas, "kids", b"audio-bytes", "audio/webm;codecs=opus")

    assert (result.text, result.provider_name) == ("xin chao", "groq")
    sent = world.requests_to(GROQ_HOST)[0]
    assert sent.url.path == "/openai/v1/audio/transcriptions"
    assert b"whisper-large-v3-turbo" in sent.content
    assert b"verbose_json" in sent.content
    assert b'filename="audio.webm"' in sent.content
    usage = quotas._used[("kids", "groq-whisper")]
    assert (usage.requests, usage.audio_seconds) == (1, 12.5)
    await client.aclose()


async def test_workers_ai_answers_while_groq_rests_and_neurons_are_counted():
    world = FakeWorld(groq_stt_status=429)
    pool, client, quotas = build(world)

    result = await transcribe(pool, client, quotas, "kids", b"audio-bytes", "audio/mp4")

    assert result.provider_name == "cloudflare"
    sent = world.requests_to(CLOUDFLARE_HOST)[0]
    assert sent.url.path == "/client/v4/accounts/acct/ai/run/@cf/openai/whisper-large-v3-turbo"
    assert sent.content == b'{"audio":"' + base64.b64encode(b"audio-bytes") + b'"}'
    usage = quotas._used[("kids", "cloudflare")]
    assert usage.neurons == pytest.approx(30 / 60 * 46.63)
    await client.aclose()


async def test_both_busy_raises():
    world = FakeWorld(groq_stt_status=503, cloudflare_stt_status=429)
    pool, client, quotas = build(world)

    with pytest.raises(AllProvidersFailed):
        await transcribe(pool, client, quotas, "kids", b"x", "audio/wav")
    await client.aclose()


@pytest.mark.parametrize(
    ("content_type", "extension"),
    [("audio/webm", "webm"), ("audio/webm;codecs=opus", "webm"), ("AUDIO/MP4", "mp4"), ("audio/mpeg", "mp3")],
)
def test_known_audio_types_give_an_extension(content_type, extension):
    assert file_extension(content_type) == extension


@pytest.mark.parametrize("content_type", [None, "", "text/plain", "application/pdf"])
def test_other_types_are_bad_input(content_type):
    with pytest.raises(BadInput):
        file_extension(content_type)
