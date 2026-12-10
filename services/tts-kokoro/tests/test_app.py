import asyncio
import threading

import httpx
import numpy as np

import config
from app import create_app
from speaker import Speaker, SpeakerBusy, Speech


class FakeSpeaker:
    """Stands in for Speaker: records what it was asked, answers with fixed bytes."""

    def __init__(self, busy: bool = False) -> None:
        self.busy = busy
        self.calls: list[tuple[str, str]] = []

    async def speak(self, text: str, voice: str) -> Speech:
        if self.busy:
            raise SpeakerBusy()
        self.calls.append((text, voice))
        return Speech(wav=b"RIFFfake", speech_ms=42)


class SlowModel:
    """Stands in for Kokoro and blocks its thread until released, like a long sentence."""

    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def create(self, text, voice, speed, lang):
        self.started.set()
        assert self.release.wait(timeout=5)
        return np.zeros(240, dtype=np.float32), config.SAMPLE_RATE


async def post_speak(speaker, body: dict) -> httpx.Response:
    app = create_app(lambda: speaker)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/speak", json=body)


def test_health():
    async def scenario() -> httpx.Response:
        app = create_app(lambda: FakeSpeaker())
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.get("/health")

    response = asyncio.run(scenario())
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_speak_returns_a_wav_with_the_speech_time():
    speaker = FakeSpeaker()
    response = asyncio.run(post_speak(speaker, {"text": "Hello there."}))
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.headers["x-speech-ms"] == "42"
    assert response.content == b"RIFFfake"
    assert speaker.calls == [("Hello there.", config.DEFAULT_VOICE)]


def test_speak_uses_an_allowed_voice():
    speaker = FakeSpeaker()
    response = asyncio.run(post_speak(speaker, {"text": "Hi.", "voice": "bm_george"}))
    assert response.status_code == 200
    assert speaker.calls == [("Hi.", "bm_george")]


def test_empty_text_is_400():
    for text in ("", "   "):
        response = asyncio.run(post_speak(FakeSpeaker(), {"text": text}))
        assert response.status_code == 400


def test_unknown_voice_is_400():
    response = asyncio.run(post_speak(FakeSpeaker(), {"text": "Hi.", "voice": "zz_nobody"}))
    assert response.status_code == 400


def test_text_over_the_limit_is_422():
    response = asyncio.run(post_speak(FakeSpeaker(), {"text": "a" * (config.MAX_TEXT_CHARS + 1)}))
    assert response.status_code == 422


def test_text_at_the_limit_is_spoken():
    response = asyncio.run(post_speak(FakeSpeaker(), {"text": "a" * config.MAX_TEXT_CHARS}))
    assert response.status_code == 200


def test_full_queue_is_503():
    response = asyncio.run(post_speak(FakeSpeaker(busy=True), {"text": "Hi."}))
    assert response.status_code == 503


def test_health_answers_while_a_slow_model_speaks():
    model = SlowModel()

    async def scenario() -> int:
        app = create_app(lambda: Speaker(model))
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                speaking = asyncio.create_task(client.post("/speak", json={"text": "A long sentence."}))
                await asyncio.to_thread(model.started.wait, 5)
                health = await client.get("/health")
                model.release.set()
                await speaking
                return health.status_code

    assert asyncio.run(scenario()) == 200
