# tts-kokoro

## What it does
Turns text into speech with **Kokoro-82M** (Apache-2.0), run with ONNX on the CPU (ADR 0002). It is the only model the core hosts, so it is the only CPU-heavy service, and it is built so it can never starve the VM.

- **Fixed CPU:** compose caps the container at `cpus: 1.0`, and ONNX runs with `ONNX_THREADS` intra-op threads and 1 inter-op thread, so it never fights for more than it has.
- **One sentence at a time:** a single worker (`speaker.py`) owns the model. Requests wait in a queue of at most `MAX_WAITING` (over it: 503, try again), and each runs off the event loop (`asyncio.to_thread`), so `/health` always answers.
- **The model files are baked into the image** at build time, downloaded from the kokoro-onnx GitHub release with their SHA-256 checked. The quantized model (`kokoro-v1.0.int8.onnx`) is the default: it is several times faster on a small CPU with no audible loss for short sentences. Nothing is downloaded at run time.
- **One voice everywhere** (`DEFAULT_VOICE` in `config.py`). The caller may name another voice only from `ALLOWED_VOICES`, so the choice can be tried before it becomes the default.
- **Pre-recording** (phase 9) will join as a low-priority queue behind live speech. Not built yet.
- Listens only on the internal Docker network; the gateway's `/tts` is its only caller.

## Inputs and outputs

| Route | In | Out |
|---|---|---|
| `GET /health` | | `{"status": "ok"}` |
| `POST /speak` | `{"text": str, 1–600 chars, "voice": str (optional, from ALLOWED_VOICES)}` | `audio/wav`, 24 kHz mono 16-bit, with `X-Speech-Ms` (time spent speaking) |

Errors: 400 empty text or unknown voice, 422 too long, 503 queue full.

**Environment:** `ONNX_THREADS` (default 1), `MAX_WAITING` (default 4). No secrets.

**Calls out to:** nothing at run time.

## How to test
- `python -m pytest services/tts-kokoro -q`: the routes with a fake speaker (no model in CI): text checks, unknown voice, the queue limit gives 503, `/health` answers while a slow fake speaks; `wav.py` writes a valid WAV header for given samples.
- Locally: `docker compose -f deploy/compose.yaml up --build tts-kokoro`, then `POST /speak` with a sentence from inside the network (or a published port in a local override). Check `docker stats`: the CPU stays at or under 100% of one core, and a second request waits for the first.
- Measure: the time to speak one 15-word sentence on the VM, written in `config.py` next to `ONNX_THREADS`.

## Pitfalls
- **Never run the model on the event loop.** One `create()` takes hundreds of milliseconds; on the loop it would freeze `/health` and every waiting request.
- **The model is loaded once,** at startup, in the lifespan. Loading per request takes seconds.
- **Check the downloaded files' SHA-256** in the Dockerfile, or a changed release could ship an unknown model.
- **Text is spoken, not shown:** no logging of it. Log the length and the milliseconds.
