import asyncio
import threading

import numpy as np
import pytest

import config
from speaker import Speaker, SpeakerBusy


class FakeModel:
    """Stands in for Kokoro: returns a short tone, and can hold a call open until released."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.started = threading.Event()
        self.release = threading.Event()
        self.release.set()

    def create(self, text, voice, speed, lang):
        self.calls.append((text, voice))
        self.started.set()
        assert self.release.wait(timeout=5)
        return np.zeros(240, dtype=np.float32), config.SAMPLE_RATE


def test_speak_returns_a_wav_and_the_time_spent():
    model = FakeModel()
    speech = asyncio.run(Speaker(model).speak("Hello there.", "af_heart"))
    assert speech.wav.startswith(b"RIFF")
    assert speech.speech_ms >= 0
    assert model.calls == [("Hello there.", "af_heart")]


def test_a_full_line_raises_busy(monkeypatch):
    monkeypatch.setattr(config, "MAX_WAITING", 1)
    model = FakeModel()
    model.release.clear()

    async def scenario() -> None:
        speaker = Speaker(model)
        speaking = asyncio.create_task(speaker.speak("one", "af_heart"))
        await asyncio.to_thread(model.started.wait, 5)
        waiting = asyncio.create_task(speaker.speak("two", "af_heart"))
        await asyncio.sleep(0.05)
        with pytest.raises(SpeakerBusy):
            await speaker.speak("three", "af_heart")
        model.release.set()
        await asyncio.gather(speaking, waiting)

    asyncio.run(scenario())
    assert [text for text, _ in model.calls] == ["one", "two"]


def test_the_line_is_open_again_once_requests_are_done():
    async def scenario() -> None:
        speaker = Speaker(FakeModel())
        for _ in range(config.MAX_WAITING + 2):
            await speaker.speak("again", "af_heart")

    asyncio.run(scenario())


def test_the_event_loop_stays_free_while_the_model_speaks():
    model = FakeModel()
    model.release.clear()

    async def scenario() -> bool:
        speaking = asyncio.create_task(Speaker(model).speak("slow", "af_heart"))
        await asyncio.to_thread(model.started.wait, 5)
        await asyncio.sleep(0)
        loop_was_free = not speaking.done()
        model.release.set()
        await speaking
        return loop_was_free

    assert asyncio.run(scenario())
