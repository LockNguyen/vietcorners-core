"""
What it does:   The HTTP routes of tts-kokoro: GET /health and POST /speak (text in, WAV out).
Concept:        Each route validates the input, calls the speaker, and returns the result. No logic lives here.
Why this design: Thin routes read the same in every service. The speaker is passed in, so tests use a fake one
                and never load a model.
Inputs/Outputs: POST /speak takes {"text", "voice"?} and returns audio/wav with the header X-Speech-Ms.
                Errors: 400 empty text or unknown voice, 422 too long, 503 queue full.
Common pitfalls: The model loads in the lifespan, once. Never log the text, only its length.
"""

import logging
from contextlib import asynccontextmanager
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

import config
from speaker import Speaker, SpeakerBusy, load_speaker

# Uvicorn does not set up the root logger, so without this our one line per request would be dropped.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("tts-kokoro")


class SpeakRequest(BaseModel):
    # Too long is a 422 from the model itself, so only the empty case is checked in the route.
    text: str = Field(max_length=config.MAX_TEXT_CHARS)
    voice: str = config.DEFAULT_VOICE


def create_app(speaker_loader: Callable[[], Speaker] = load_speaker) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.speaker = speaker_loader()
        yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/speak")
    async def speak(request: SpeakRequest, http_request: Request) -> Response:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="text is empty")
        if request.voice not in config.ALLOWED_VOICES:
            raise HTTPException(status_code=400, detail="unknown voice")
        try:
            speech = await http_request.app.state.speaker.speak(request.text, request.voice)
        except SpeakerBusy:
            logger.warning("POST /speak 503 chars=%d queue full", len(request.text))
            raise HTTPException(status_code=503, detail="busy, try again")
        logger.info(
            "POST /speak 200 chars=%d speech_ms=%d bytes=%d", len(request.text), speech.speech_ms, len(speech.wav)
        )
        return Response(
            content=speech.wav, media_type="audio/wav", headers={"X-Speech-Ms": str(speech.speech_ms)}
        )

    return app


app = create_app()
