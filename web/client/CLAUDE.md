# client

## What it does
The one way an app's browser code calls the gateway (`services/gateway`), so timeouts, retries and log lines are handled in one place. It also speaks with the phone's own voice when the gateway can't, and records the person's answer for the gateway's speech-to-text.

- **`createGatewayClient({ baseUrl, accessToken, app })`:** `accessToken` is a function that returns the signed-in user's Supabase access token (the gateway trusts it, ADR 0004). It is called before every request, so a refreshed token is always used.
- **Timeouts:** every call has its own (`LLM_FIRST_PIECE_MS` until the first streamed piece, `STT_MS`, `TTS_MS`): a timer combined with the caller's own signal (`AbortSignal.any`). A timer, not `AbortSignal.timeout`, because the LLM's must stop counting at the first piece, or it would cut off a long reply.
- **Retry with backoff** for weak connections: a network error, a timeout or an `error` event before anything arrived, or any 5xx (a proxy's 502 or 504 too) is retried up to `RETRIES` times (0.5 s, then 1.5 s). A 4xx is never retried. A stream that has already given pieces is never retried: the caller has shown them.
- **`llm(messages, { signal })`** is an async iterator of text pieces, read from the gateway's Server-Sent Events. It ends at `done`, and throws `GatewayError("busy")` on an `error` event, or `GatewayError("network")` when the stream ends without `done`.
- **`transcribe(audio: Blob)`** → `string`. **`speak(text)`** → a `Blob` (WAV) the app plays.
- **Log lines:** one `console.info` per call, failed calls included, structured: `{ route, status, ms, retries, app }` (`status` 0 when no answer arrived). Never the text, the audio or the token.
- **The phone's own voice** (`phoneVoice`): `speechSynthesis` with an English voice, for when the gateway can't speak (the app shows its "voice is napping" badge).
  - **The iPhone unlock tap:** iOS plays speech only after a speech call inside a tap. `unlockPhoneVoice()` speaks an empty utterance; the app calls it from the first tap (onboarding or the first Start), once.
- **The mic** (`recorder`): one take at a time, for "tap to talk, tap to send". `start({ maxMs, onLimit })` asks for the mic (the browser asks the person the first time) and records; `stop()` gives the audio as a `Blob` for `transcribe`; at `maxMs` it stops on its own and hands the audio to `onLimit`; `cancel()` throws a take away. It records `audio/webm` (Chrome, Android) or `audio/mp4` (iPhones), both accepted by `/stt`, and releases the mic after each take, so the phone's "mic in use" light goes off.

## Inputs and outputs
`index.ts`:

| Export | What |
|---|---|
| `createGatewayClient(options)` | `{ llm, transcribe, speak }` as above |
| `type ChatMessage` | `{ role: "system" \| "user" \| "assistant"; content: string }` |
| `class GatewayError` | `kind`: `"unauthorized"` (401, 403) `\| "rate-limited"` (429) `\| "busy"` (5xx) `\| "bad-request"` (other 4xx) `\| "network"`; `status` when there was one |
| `type GatewayClient`, `GatewayClientOptions`, `GatewayErrorKind` | The types. Options also take `fetch` and `sleep`, for tests |
| `phoneVoice` | `{ unlock(): void; speak(text): Promise<void>; available(): boolean }` |
| `recorder` | `{ available(): boolean; recording(): boolean; start({ maxMs, onLimit }): Promise<void>; stop(): Promise<Blob>; cancel(): void }` |
| `class RecorderError` | `kind`: `"unavailable"` (no mic, or the browser can't record) `\| "denied"` (the person said no) `\| "busy"` (a second start, or a stop with no take) |
| `type Recorder`, `RecorderErrorKind` | The types |

No CSS. No environment variables: the app passes `baseUrl` (from its own `NEXT_PUBLIC_GATEWAY_URL`).

## How to test
- `npm test` (no network: `fetch` is a fake passed in through `options.fetch`, defaulting to the global one):
  - `llm` yields the pieces of a fake SSE body split at awkward places (mid-line, mid-JSON), ends at `done`, throws `busy` on `error`.
  - Retries: a 503 then 200 succeeds with `retries: 1`; a 401 throws `unauthorized` at once; a timeout before the first piece retries; a stream that broke after a piece does not.
  - The token function is called on every request.
  - The log line has no text.
  - `recorder.test.ts` (a fake mic, fake timers): a take's audio; a second start and a stop without a take refused; the limit stops on its own and hands the audio over, and a stop before it cancels the timer; cancel; "unavailable" and "denied".
- In a browser: with the first screen that uses it (Kids OS, phase 9), against the local gateway (`deploy/CLAUDE.md`) signed in on the local Supabase. That is also where the iPhone unlock tap and the phone's voice are first tried on a device.

## Pitfalls
- **SSE pieces don't arrive on line boundaries.** Keep a buffer and split on blank lines; never parse a chunk on its own.
- **Never retry a POST that already streamed,** or the user hears the start twice.
- **iOS speech needs the unlock tap** inside a real user gesture, once per page load.
- **The token is a bearer secret:** never log it, never put it in a URL.
- **The mic needs HTTPS** (or localhost) and a tap: call `recorder.start` from a tap, or the browser refuses. A refusal is remembered by the browser; the app should say how to allow the mic in the phone's settings.
- **Release the mic.** A take that is neither stopped nor cancelled (the person left the screen) keeps the mic on: call `cancel()` when the screen goes.
