"""
What it does:   Turns audio into text with Groq Whisper, or Workers AI Whisper while Groq rests (ADR 0002), and
                counts the audio seconds the provider reports.
Concept:        Two providers, two request shapes, one answer: `SttReply(text, audio_seconds, neurons)`.
Why this design: The pool does the rotating; this file only knows how to talk to each Whisper. Groq takes a
                multipart file and returns `duration` when asked for `verbose_json`. Workers AI takes the audio as
                base64 in JSON and returns the duration in `result.transcription_info`. The duration counts against
                the quota (Groq: audio seconds a day; Workers AI: Neurons per audio minute).
Inputs/Outputs: `transcribe(pool, client, quotas, app, audio, content_type)` -> `Transcription(text, provider_name)`.
                A type that is not audio we accept -> BadInput. All providers busy -> AllProvidersFailed.
Common pitfalls:
  - The Workers AI request and response shapes are from Cloudflare's docs and API examples but were NOT run against
    the live API when this was written. If /stt falls over to Workers AI and fails, check them first.
  - Count the provider's `duration`, not the length of the upload.
  - Base64 of a 10 MB upload takes a few milliseconds of CPU: fine on the event loop, but do not raise the limit
    far without moving it to a thread.
"""

import base64
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ValidationError

from config import AUDIO_FILE_EXTENSIONS, CLOUDFLARE_WHISPER_NEURONS_PER_AUDIO_MINUTE
from errors import BadInput
from providers import Provider, ProviderBusy, ProviderPool, send_to_provider
from quotas import Quotas, Usage

SECONDS_PER_MINUTE = 60


class GroqTranscription(BaseModel):
    text: str
    duration: float


class TranscriptionInfo(BaseModel):
    duration: float


class CloudflareResult(BaseModel):
    text: str
    transcription_info: TranscriptionInfo


class CloudflareTranscription(BaseModel):
    result: CloudflareResult


@dataclass(frozen=True)
class SttReply:
    text: str
    audio_seconds: float
    neurons: float


@dataclass(frozen=True)
class Transcription:
    text: str
    provider_name: str


def file_extension(content_type: str | None) -> str:
    mime_type = (content_type or "").split(";")[0].strip().lower()  # "audio/webm;codecs=opus" -> "audio/webm"
    extension = AUDIO_FILE_EXTENSIONS.get(mime_type)
    if extension is None:
        raise BadInput("Send audio as webm, ogg, mp4, m4a, wav or mp3.")
    return extension


async def transcribe_with_groq(
    client: httpx.AsyncClient, provider: Provider, audio: bytes, extension: str
) -> SttReply:
    request = client.build_request(
        "POST",
        f"{provider.base_url}/audio/transcriptions",
        headers={"Authorization": f"Bearer {provider.api_key}"},
        data={"model": provider.model, "response_format": "verbose_json"},
        files={"file": (f"audio.{extension}", audio)},
    )
    response = await send_to_provider(client, request, stream=False)
    try:
        reply = GroqTranscription.model_validate_json(response.content)
    except ValidationError as error:
        raise ProviderBusy("unreadable reply") from error
    return SttReply(reply.text, reply.duration, neurons=0.0)


async def transcribe_with_cloudflare(
    client: httpx.AsyncClient, provider: Provider, audio: bytes, extension: str
) -> SttReply:
    request = client.build_request(
        "POST",
        f"{provider.base_url}/{provider.model}",
        headers={"Authorization": f"Bearer {provider.api_key}"},
        json={"audio": base64.b64encode(audio).decode("ascii")},
    )
    response = await send_to_provider(client, request, stream=False)
    try:
        reply = CloudflareTranscription.model_validate_json(response.content).result
    except ValidationError as error:
        raise ProviderBusy("unreadable reply") from error
    duration = reply.transcription_info.duration
    neurons = duration / SECONDS_PER_MINUTE * CLOUDFLARE_WHISPER_NEURONS_PER_AUDIO_MINUTE
    return SttReply(reply.text, duration, neurons)


# Provider name -> how to talk to it.
TRANSCRIBERS: dict[str, Callable[[httpx.AsyncClient, Provider, bytes, str], Awaitable[SttReply]]] = {
    "groq": transcribe_with_groq,
    "cloudflare": transcribe_with_cloudflare,
}


async def transcribe(
    pool: ProviderPool,
    client: httpx.AsyncClient,
    quotas: Quotas,
    app: str,
    audio: bytes,
    content_type: str | None,
) -> Transcription:
    extension = file_extension(content_type)

    async def attempt(provider: Provider) -> SttReply:
        return await TRANSCRIBERS[provider.name](client, provider, audio, extension)

    reply, provider = await pool.ask(attempt)
    quotas.record(
        app, provider.quota, Usage(requests=1, audio_seconds=reply.audio_seconds, neurons=reply.neurons)
    )
    return Transcription(reply.text, provider.name)
