"""
What it does:   Owns the Kokoro model and speaks one text at a time, with a bounded line of requests waiting.
Concept:        A lock lets one request use the model; the rest wait in order, up to MAX_WAITING. The model
                call runs in a thread (asyncio.to_thread), so the event loop stays free for /health.
Why this design: One model, one speaker: ONNX already uses the whole CPU budget, so a second parallel call would
                only slow both. A full line says "try again" (503) instead of piling up speech nobody waits for.
Inputs/Outputs: speak(text, voice) returns a Speech (WAV bytes and the milliseconds spent speaking).
                Raises SpeakerBusy when MAX_WAITING requests are already waiting.
Common pitfalls: The model is loaded once by load_speaker(), at startup. Never call create() on the event loop.
                Never log the text, only its length.
"""

import asyncio
import time
from dataclasses import dataclass

import onnxruntime
from kokoro_onnx import Kokoro

import config
from wav import to_wav_bytes


class SpeakerBusy(Exception):
    """Too many requests are already waiting; the caller should try again."""


@dataclass(frozen=True)
class Speech:
    wav: bytes
    speech_ms: int


class Speaker:
    def __init__(self, model: Kokoro) -> None:
        self._model = model
        self._turn = asyncio.Lock()
        self._waiting = 0

    async def speak(self, text: str, voice: str) -> Speech:
        if self._waiting >= config.MAX_WAITING:
            raise SpeakerBusy()
        self._waiting += 1
        try:
            await self._turn.acquire()
        finally:
            self._waiting -= 1
        try:
            return await asyncio.to_thread(self._speak_now, text, voice)
        finally:
            self._turn.release()

    def _speak_now(self, text: str, voice: str) -> Speech:
        started = time.perf_counter()
        samples, sample_rate = self._model.create(text, voice=voice, speed=config.SPEED, lang=config.LANGUAGE)
        wav = to_wav_bytes(samples, sample_rate)
        return Speech(wav=wav, speech_ms=round((time.perf_counter() - started) * 1000))


def load_speaker() -> Speaker:
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = config.ONNX_THREADS
    options.inter_op_num_threads = config.ONNX_INTER_OP_THREADS
    session = onnxruntime.InferenceSession(
        config.MODEL_PATH, sess_options=options, providers=["CPUExecutionProvider"]
    )
    return Speaker(Kokoro.from_session(session, config.VOICES_PATH))
