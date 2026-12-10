# gateway

## What it does
The one door to AI for every VietCorners app (`docs/architecture.md`). It **only forwards**: it checks who is calling, picks a provider, meters the free quotas, and passes the answer back. No model runs here.

- **Who is calling** (ADR 0004): every route but `/health` needs `Authorization: Bearer <Supabase access token>`. `auth.py` verifies it with the app's JWKS (fetched once, cached for `JWKS_CACHE_SECONDS`, refetched when a token names an unknown `kid`, but at most once per `JWKS_REFETCH_MIN_SECONDS` so made-up `kid`s can't make the gateway hammer Supabase; keys that can't be fetched give 503, not 401), checks `iss`, `aud == "authenticated"` and `exp`, and returns `Caller(app, user_id)`.
- **Per-user rate limit** (`limits.py`): at most `USER_REQUESTS_PER_MINUTE` requests per user per route, a sliding window in memory. Over it: 429.
- **The provider pool** (`providers.py`): VietCorner's `rag/providers.py` rebuilt async. Same rules: providers in order of preference; **busy** (429, 5xx, timeout, network) rests 60 s, doubling to 15 min, and one success forgives; **broken** (401, 403, 404) is dropped until restart; **one deadline** covers every attempt, and each provider gets at most `PROVIDER_TIMEOUT_SECONDS` of it. A hung provider is cancelled at its share (`asyncio.timeout`). Budgets: `/llm` 8 s in all and 4 s per provider, `/stt` 10 s and 6 s (`config.py`). The network call is a parameter, so the rotation is tested with fakes.
- **Quotas** (`quotas.py`), new here: each provider's free daily limits are in `config.py` (requests, tokens or Neurons, audio seconds). Use is counted per quota bucket and per app (for the log). The buckets are `groq`, `groq-2` and `groq-whisper` (Groq limits each model on its own) and `cloudflare` (one Neuron allowance shared by chat and Whisper). A provider at `QUOTA_SAFETY_SHARE` (90%) of any of its limits is skipped like a resting one, so the switch happens **before** the limit is hit. Counts reset at 00:00 UTC. At each reset, and when the service stops, it writes **one log line per app and provider**: `quota day=2026-12-10 app=kids provider=groq requests=41 tokens=18230 audio_seconds=0 neurons=0 share=0.09`. `share` is the bucket's total over every app, because the limit belongs to the account.
  - Counts live in memory: a restart starts the day from zero. The pool still rests a provider that answers 429, so the cost of a restart is at most a few refused calls.
- **`/llm`** streams. The reply is Server-Sent Events: `data: {"text": "…"}` per piece, then `data: {"done": true, "provider": "groq"}`. If no provider can start, it answers 503 before streaming. Once streaming has started, a provider failure ends the stream with `data: {"error": "busy"}` (the client shows what it has and offers to retry). Tokens are counted from the provider's `usage` (`stream_options.include_usage`), or estimated at 4 characters a token when a provider sends none.
- **`/stt`** sends the audio to Groq Whisper, then Workers AI Whisper while Groq rests (ADR 0002). Audio seconds are counted from the provider's reported duration.
- **`/tts`** forwards to `tts-kokoro` on the internal network and streams its WAV back. Kokoro has no quota; it is only logged.
- **One request log line** per call (but not `/health`, which Docker calls every 30 s): route, app, status, provider, milliseconds, sizes. Never the text, the audio or the user id.

## Inputs and outputs

| Route | In | Out |
|---|---|---|
| `GET /health` | | `{"status": "ok"}` |
| `POST /llm` | `{"messages": [{"role": "system"\|"user"\|"assistant", "content": str}], "max_tokens": int ≤ 1024 (default 400)}`; at most 40 messages and 24,000 characters in all | SSE as above |
| `POST /stt` | multipart `audio` (webm, ogg, mp4, m4a, wav, mp3; ≤ 10 MB) | `{"text": str, "provider": str}` |
| `POST /tts` | `{"text": str ≤ 600 chars}` | `audio/wav` |

The token is checked before the body is read, and error bodies never echo the input. Errors follow `services/CLAUDE.md`: 400 bad input, 422 too long (messages, characters, `max_tokens`, text or audio size), 401 no or bad token, 429 over the per-user limit, 503 every provider busy, out of quota or timed out.

**Environment** (`.env`, never committed; `.env.example` lists them):

| Name | What |
|---|---|
| `APPS` | `name=supabase_url` pairs, comma-separated: `kids=https://xyz.supabase.co,demo=http://127.0.0.1:54321` |
| `ALLOWED_ORIGINS` | The apps' web origins, comma-separated, for CORS |
| `GROQ_API_KEY` | Groq. Providers without a key are skipped |
| `GROQ_CHAT_MODEL`, `GROQ_CHAT_MODEL_2` | Groq chat models (Groq limits each model separately) |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_CHAT_MODEL` | Workers AI. The model must be one whose Neuron price is in `config.py`, or the gateway refuses to start |
| `KOKORO_URL` | Default `http://tts-kokoro:8000` |
| `QUOTA_GROQ_REQUESTS`, `QUOTA_GROQ_TOKENS`, `QUOTA_GROQ_2_…`, `QUOTA_GROQ_WHISPER_AUDIO_SECONDS`, `QUOTA_CLOUDFLARE_NEURONS` | Optional overrides of the daily limits in `config.py` (all listed in `.env.example`) |

**Calls out to:** Groq (`https://api.groq.com/openai/v1`), Workers AI (`https://api.cloudflare.com/client/v4/accounts/<id>/ai/…`), each app's Supabase JWKS, and `tts-kokoro`.

**Daily limits in `config.py`** (each with its source and the date it was read):
- Workers AI: 10,000 Neurons a day, reset 00:00 UTC; Whisper large-v3-turbo 46.63 Neurons per audio minute; chat Neurons per million tokens by model (pricing page, read 2026-12-10).
- Groq: requests and tokens per day per model, and Whisper audio seconds per day. **Copy them from your Groq console** (Settings → Limits): the public page shows the Developer plan's numbers, not the free plan's. Until then the config holds conservative placeholders, marked as such.

## How to test
- `python -m pytest services/gateway -q`:
  - `providers`: order of preference; busy rests and doubles; one success forgives; broken is dropped; the deadline stops the rotation; a provider over its quota share is skipped.
  - `quotas`: counting per provider and per app; the 90% switch; the UTC reset writes one line per app and provider.
  - `auth`: a token signed by a test key passes; wrong issuer, wrong audience, expired, unknown key, bad signature and no token give 401 (keys made in the test with `cryptography`, a fake JWKS).
  - `limits`: the window slides; another user is not affected.
  - `app`: each route with fake providers and a fake Kokoro (`httpx.MockTransport`); `/llm` streams pieces then `done`; errors map to their status codes.
  - **No blocking:** a test fails if any module imports `requests` or calls `time.sleep`.
- Locally: `docker compose -f deploy/compose.yaml up gateway tts-kokoro`, then call `/llm` with a token from the demo's local Supabase. Stop it and read the quota lines in `docker compose logs gateway`.

## Pitfalls
- **Workers AI Whisper's request shape is unverified** (`{"audio": base64}` → `result.text`, `result.transcription_info.duration`): Cloudflare's page doesn't show it. Check it with the first real key; a malformed reply counts as busy.
- **Upload size:** a multipart body can't be size-checked before it is read, so Caddy caps the request size in front of the gateway.
- **Never log a token, a user id, text or audio.** The log line has sizes and timings only.
- **Busy versus broken** (from VietCorner): treating a timeout as broken removes a good provider until restart; treating a wrong model id as busy retries it forever.
- **The deadline covers the whole request.** Four slow providers must not add up to four timeouts.
- **Count the provider's own numbers** (its `usage`, its audio duration), not what the client claims.
- **Streaming starts once.** Pick the provider and get its first piece before sending the 200; after that, errors can only end the stream.
- **One shared `httpx.AsyncClient`**, created in the app's lifespan and closed with it.
