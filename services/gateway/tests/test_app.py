"""
What it does:   Tests app.py: every route end to end, with the real pool, quotas and auth over fake outside services.
Concept:        `create_app` gets the settings and a MockTransport; the test talks to it through httpx's ASGI transport.
Why this design: Routes are thin, so the useful test is the whole path: token in, status and body out, with fake
                providers and a fake Kokoro. Error mapping is the contract in services/CLAUDE.md.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: The request log line must never hold a token, a user id or text; one test reads it back to check.
"""

import json
import logging

import httpx
import pytest

from app import create_app
from config import DailyLimits
from fakes import KOKORO_HOST, FakeWorld, make_settings

MESSAGES = {"messages": [{"role": "user", "content": "Hello there"}]}


@pytest.fixture
async def world():
    return FakeWorld()


@pytest.fixture
async def gateway(world):
    """(client talking to the gateway, a function that makes a valid auth header)."""
    app = create_app(make_settings(), transport=world.transport())
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as client:
            yield client


def sign_in(world: FakeWorld, **claims) -> dict[str, str]:
    return {"Authorization": f"Bearer {world.signing_key.token(**claims)}"}


def parse_events(body: str) -> list[dict]:
    return [json.loads(block.removeprefix("data: ")) for block in body.split("\n\n") if block]


async def test_health_needs_no_token(gateway):
    response = await gateway.get("/health")

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.parametrize("route", ["/llm", "/stt", "/tts"])
async def test_every_route_but_health_needs_a_token(gateway, route):
    response = await gateway.post(route, json=MESSAGES)

    assert response.status_code == 401


async def test_llm_streams_pieces_then_done(gateway, world):
    response = await gateway.post("/llm", json=MESSAGES, headers=sign_in(world))

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert parse_events(response.text) == [
        {"text": "Hel"},
        {"text": "lo"},
        {"done": True, "provider": "groq"},
    ]


async def test_llm_fails_over_to_the_next_provider_before_streaming(gateway, world):
    world.groq_status = 429

    response = await gateway.post("/llm", json=MESSAGES, headers=sign_in(world))

    assert parse_events(response.text)[-1] == {"done": True, "provider": "cloudflare"}


async def test_llm_answers_503_when_every_provider_is_busy(gateway, world):
    world.groq_status = 429
    world.cloudflare_status = 500

    response = await gateway.post("/llm", json=MESSAGES, headers=sign_in(world))

    assert response.status_code == 503


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"messages": []},
        {"messages": [{"role": "robot", "content": "x"}]},
        {"messages": [{"role": "user"}]},
        {**MESSAGES, "max_tokens": 0},
    ],
)
async def test_llm_bad_input_is_400_and_never_echoes_it(gateway, world, body):
    response = await gateway.post("/llm", json=body, headers=sign_in(world))

    assert response.status_code == 400
    assert "robot" not in response.text


async def test_llm_not_json_is_400(gateway, world):
    response = await gateway.post("/llm", content=b"not json", headers=sign_in(world))

    assert response.status_code == 400


@pytest.mark.parametrize(
    "body",
    [
        {"messages": [{"role": "user", "content": "x"}] * 41},
        {"messages": [{"role": "user", "content": "x" * 24_001}]},
        {**MESSAGES, "max_tokens": 1025},
    ],
)
async def test_llm_too_long_is_422(gateway, world, body):
    response = await gateway.post("/llm", json=body, headers=sign_in(world))

    assert response.status_code == 422


async def test_stt_returns_text_and_provider(gateway, world):
    files = {"audio": ("rec.webm", b"audio", "audio/webm")}

    response = await gateway.post("/stt", files=files, headers=sign_in(world))

    assert (response.status_code, response.json()) == (200, {"text": "xin chao", "provider": "groq"})


async def test_stt_without_audio_field_is_400(gateway, world):
    response = await gateway.post("/stt", data={"other": "x"}, headers=sign_in(world))

    assert response.status_code == 400


async def test_stt_wrong_type_is_400(gateway, world):
    files = {"audio": ("note.txt", b"text", "text/plain")}

    response = await gateway.post("/stt", files=files, headers=sign_in(world))

    assert response.status_code == 400


async def test_stt_over_ten_megabytes_is_422(gateway, world):
    files = {"audio": ("big.webm", b"x" * (10 * 1024 * 1024 + 1), "audio/webm")}

    response = await gateway.post("/stt", files=files, headers=sign_in(world))

    assert response.status_code == 422


async def test_stt_503_when_both_whisper_providers_are_busy(gateway, world):
    world.groq_stt_status = 429
    world.cloudflare_stt_status = 429
    files = {"audio": ("rec.webm", b"audio", "audio/webm")}

    response = await gateway.post("/stt", files=files, headers=sign_in(world))

    assert response.status_code == 503


async def test_tts_streams_the_wav_back(gateway, world):
    response = await gateway.post("/tts", json={"text": "Xin chao"}, headers=sign_in(world))

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == b"RIFF....WAVE"
    assert len(world.requests_to(KOKORO_HOST)) == 1


async def test_tts_busy_kokoro_is_503(gateway, world):
    world.kokoro_status = 503

    response = await gateway.post("/tts", json={"text": "Xin chao"}, headers=sign_in(world))

    assert response.status_code == 503


@pytest.mark.parametrize(("text", "status"), [("", 400), ("   ", 400), ("x" * 601, 422)])
async def test_tts_checks_the_text(gateway, world, text, status):
    response = await gateway.post("/tts", json={"text": text}, headers=sign_in(world))

    assert response.status_code == status


async def test_over_the_per_user_limit_is_429_but_another_user_is_fine(gateway, world):
    for _ in range(60):
        assert (await gateway.post("/tts", json={"text": "hi"}, headers=sign_in(world, sub="ann"))).status_code == 200

    over = await gateway.post("/tts", json={"text": "hi"}, headers=sign_in(world, sub="ann"))
    other = await gateway.post("/tts", json={"text": "hi"}, headers=sign_in(world, sub="ben"))

    assert (over.status_code, other.status_code) == (429, 200)


async def test_a_provider_near_its_daily_limit_is_skipped(world):
    limits = {"groq": DailyLimits(requests=10, tokens=1000)}
    app = create_app(make_settings(daily_limits=limits), transport=world.transport())
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway.test") as client:
            world.groq_usage = (500, 450)  # 950 of 1000 tokens: past 90%
            first = await client.post("/llm", json=MESSAGES, headers=sign_in(world))
            second = await client.post("/llm", json=MESSAGES, headers=sign_in(world))

    assert parse_events(first.text)[-1]["provider"] == "groq"
    assert parse_events(second.text)[-1]["provider"] == "groq-2"  # groq has no room; groq-2 has no limit set here


async def test_cors_allows_the_apps_origin(gateway):
    response = await gateway.options(
        "/llm",
        headers={
            "Origin": "https://kids.example.test",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.headers["access-control-allow-origin"] == "https://kids.example.test"


async def test_one_log_line_per_request_without_secrets_or_text(gateway, world, caplog):
    headers = sign_in(world, sub="secret-user-id")
    with caplog.at_level(logging.INFO, logger="gateway.request"):
        await gateway.post("/llm", json=MESSAGES, headers=headers)

    lines = [record.getMessage() for record in caplog.records]
    assert len(lines) == 1
    assert lines[0].startswith("request route=/llm app=kids status=200 provider=groq ms=")
    assert "bytes_in=11" in lines[0]
    for secret in ("secret-user-id", "Hello there", headers["Authorization"].split()[1]):
        assert secret not in lines[0]


async def test_refused_requests_are_logged_too(gateway, caplog):
    with caplog.at_level(logging.INFO, logger="gateway.request"):
        await gateway.post("/llm", json=MESSAGES)

    assert "route=/llm app=- status=401" in caplog.records[0].getMessage()


async def test_health_checks_are_not_logged(gateway, caplog):
    with caplog.at_level(logging.INFO, logger="gateway.request"):
        await gateway.get("/health")

    assert caplog.records == []




async def test_stopping_the_service_writes_the_quota_lines(world, caplog):
    app = create_app(make_settings(), transport=world.transport())
    with caplog.at_level(logging.INFO, logger="gateway.quota"):
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway.test") as client:
                await client.post("/llm", json=MESSAGES, headers=sign_in(world))
            assert caplog.records == []  # nothing is written while the day is running

    assert len(caplog.records) == 1
    assert " app=kids provider=groq requests=1 tokens=15 " in caplog.records[0].getMessage()
