"""
What it does:   Asks `tts-kokoro` (on the internal network) to speak a text and streams the WAV it returns.
Concept:        A plain forward: the gateway checks who is calling, Kokoro does the speaking.
Why this design: Kokoro has no quota and there is no second voice to fall back to (ADR 0002), so there is no pool:
                busy or unreachable is simply "try again" (503). The response is opened before the gateway's own
                200 is sent, so a busy Kokoro becomes a real 503, and then streamed so the first audio is not
                held back until the whole file is ready.
Inputs/Outputs: `open_speech(client, kokoro_url, text)` -> an open streamed response; `stream_audio(response)` ->
                async iterator of bytes. Kokoro busy, slow or down -> Unavailable (503).
Common pitfalls:
  - Kokoro answering 4xx means we sent something it does not accept (our bug), so it is not hidden as a 503.
  - Close the response when the client leaves: `stream_audio` does, in `finally`.
"""

from collections.abc import AsyncIterator

import httpx

from config import TTS_TIMEOUT_SECONDS
from errors import Unavailable

BUSY_MESSAGE = "Speech is busy, try again."


async def open_speech(client: httpx.AsyncClient, kokoro_url: str, text: str) -> httpx.Response:
    request = client.build_request(
        "POST", f"{kokoro_url}/speak", json={"text": text}, timeout=TTS_TIMEOUT_SECONDS
    )
    try:
        response = await client.send(request, stream=True)
    except httpx.HTTPError as error:
        raise Unavailable(BUSY_MESSAGE) from error
    if response.status_code >= 500:
        await response.aclose()
        raise Unavailable(BUSY_MESSAGE)
    if not response.is_success:
        await response.aclose()
        response.raise_for_status()  # a 4xx from Kokoro is our bug: let it be a 500
    return response


async def stream_audio(response: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in response.aiter_bytes():
            yield chunk
    finally:
        await response.aclose()
