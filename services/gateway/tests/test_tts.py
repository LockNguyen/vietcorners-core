"""
What it does:   Tests tts.py: the forward to Kokoro and how its failures map.
Concept:        A MockTransport plays Kokoro.
Why this design: Busy must become a 503 before streaming starts; a 4xx must stay a visible bug.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: Kokoro answering 503 is "try again" (Unavailable), not our bug.
"""

import httpx
import pytest

from errors import Unavailable
from tts import open_speech, stream_audio


def kokoro(status: int, content: bytes = b"RIFFwav") -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(status, content=content)))


async def test_forwards_the_text_and_streams_the_wav_back():
    seen = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"RIFFwav")

    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
        response = await open_speech(client, "http://kokoro.test", "Xin chao")
        body = b"".join([chunk async for chunk in stream_audio(response)])

    assert body == b"RIFFwav"
    assert seen[0].url == "http://kokoro.test/speak"
    assert seen[0].content == b'{"text":"Xin chao"}'


@pytest.mark.parametrize("status", [500, 503])
async def test_a_busy_kokoro_is_unavailable(status):
    async with kokoro(status) as client:
        with pytest.raises(Unavailable):
            await open_speech(client, "http://kokoro.test", "hi")


async def test_an_unreachable_kokoro_is_unavailable():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    async with httpx.AsyncClient(transport=httpx.MockTransport(refuse)) as client:
        with pytest.raises(Unavailable):
            await open_speech(client, "http://kokoro.test", "hi")


async def test_a_4xx_from_kokoro_is_our_bug_not_a_503():
    async with kokoro(400) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await open_speech(client, "http://kokoro.test", "hi")
