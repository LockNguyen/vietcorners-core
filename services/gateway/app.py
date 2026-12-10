"""
What it does:   The gateway's routes: /health, /llm (streamed), /stt, /tts. Each one checks who is calling,
                calls one plain function, and returns the result. No model runs here.
Concept:        validate -> call -> return. The logic lives in llm.py, stt.py and tts.py; the rules in auth.py,
                limits.py, providers.py and quotas.py.
Why this design: `create_app` takes its settings and the HTTP transport as parameters, so the tests build the whole
                gateway with fake providers (`httpx.MockTransport`) and no network. The one shared
                `httpx.AsyncClient` is created in the lifespan and closed with it. A background task writes the
                quota log at each UTC midnight, and the lifespan writes it once more when the service stops.
Inputs/Outputs: See services/gateway/CLAUDE.md for the routes and the environment variables.
Common pitfalls:
  - Every error body is `{"detail": message}` and never echoes the user's input. Each route checks the caller
    BEFORE it reads the body, so a stranger's upload is never parsed.
  - A route that calls a blocking function freezes /health and every stream. Awaitable calls only.
"""

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.datastructures import UploadFile

from access import Access
from auth import Authenticator
from config import (
    LLM_DEADLINE_SECONDS,
    LLM_PROVIDER_TIMEOUT_SECONDS,
    MAX_AUDIO_BYTES,
    STT_DEADLINE_SECONDS,
    STT_PROVIDER_TIMEOUT_SECONDS,
    Settings,
    load_settings,
)
from errors import BadInput, GatewayError, TooLong
from limits import RateLimiter
from llm import open_chat
from providers import AllProvidersFailed, ProviderPool, chat_providers, stt_providers
from quotas import Quotas, reset_every_midnight
from requestlog import RequestLogMiddleware, info_of
from schemas import LlmRequest, SpeakRequest, check_llm_request, check_speak_request, parse_body
from sse import stream_events
from stt import transcribe
from tts import open_speech, stream_audio

logger = logging.getLogger("gateway")


@dataclass
class Services:
    """Everything a route needs, built once per run in the lifespan."""

    settings: Settings
    client: httpx.AsyncClient
    access: Access
    quotas: Quotas
    llm_pool: ProviderPool
    stt_pool: ProviderPool


def build_services(settings: Settings, client: httpx.AsyncClient) -> Services:
    quotas = Quotas(settings.daily_limits)
    return Services(
        settings=settings,
        client=client,
        access=Access(Authenticator(settings.apps, client), RateLimiter()),
        quotas=quotas,
        llm_pool=ProviderPool(
            chat_providers(settings),
            quotas.has_room,
            deadline_seconds=LLM_DEADLINE_SECONDS,
            provider_timeout_seconds=LLM_PROVIDER_TIMEOUT_SECONDS,
        ),
        stt_pool=ProviderPool(
            stt_providers(settings),
            quotas.has_room,
            deadline_seconds=STT_DEADLINE_SECONDS,
            provider_timeout_seconds=STT_PROVIDER_TIMEOUT_SECONDS,
        ),
    )


def create_app(settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(transport=transport) as client:
            services = build_services(settings, client)
            app.state.services = services
            midnight_task = asyncio.create_task(reset_every_midnight(services.quotas))
            try:
                yield
            finally:
                midnight_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await midnight_task
                services.quotas.write_log()

    app = FastAPI(title="gateway", lifespan=lifespan)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(GatewayError)
    async def answer_gateway_error(request: Request, error: GatewayError) -> JSONResponse:
        if isinstance(error, AllProvidersFailed):
            logger.warning("no provider could answer: %s", " | ".join(error.reasons))
        return JSONResponse({"detail": error.message}, status_code=error.status_code)

    def services_of(request: Request) -> Services:
        return request.app.state.services

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/llm")
    async def llm(request: Request) -> StreamingResponse:
        services = services_of(request)
        caller = await services.access.check(request, "llm")
        body = parse_body(LlmRequest, await request.body())
        check_llm_request(body)
        chat = await open_chat(services.llm_pool, services.client, services.quotas, caller.app, body)
        info = info_of(request)
        info.provider = chat.provider_name
        info.bytes_in = sum(len(message.content) for message in body.messages)
        return StreamingResponse(stream_events(chat), media_type="text/event-stream")

    @app.post("/stt")
    async def stt(request: Request) -> dict[str, str]:
        services = services_of(request)
        caller = await services.access.check(request, "stt")
        form = await request.form()
        audio = form.get("audio")
        if not isinstance(audio, UploadFile):
            raise BadInput("Send the recording as the multipart field 'audio'.")
        data = await audio.read(MAX_AUDIO_BYTES + 1)
        if len(data) > MAX_AUDIO_BYTES:
            raise TooLong("The recording is over 10 MB.")
        transcription = await transcribe(
            services.stt_pool, services.client, services.quotas, caller.app, data, audio.content_type
        )
        info = info_of(request)
        info.provider = transcription.provider_name
        info.bytes_in = len(data)
        return {"text": transcription.text, "provider": transcription.provider_name}

    @app.post("/tts")
    async def tts(request: Request) -> StreamingResponse:
        services = services_of(request)
        await services.access.check(request, "tts")
        body = parse_body(SpeakRequest, await request.body())
        check_speak_request(body)
        response = await open_speech(services.client, services.settings.kokoro_url, body.text)
        info = info_of(request)
        info.provider = "kokoro"
        info.bytes_in = len(body.text)
        return StreamingResponse(stream_audio(response), media_type="audio/wav")

    return app


# One line per request is written by requestlog.py, so uvicorn's access log (--no-access-log in the Dockerfile)
# and httpx's line per outgoing call would only repeat it.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
app = create_app(load_settings(os.environ))
