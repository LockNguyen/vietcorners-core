# vietcorners-core: architecture

Everything VietCorners apps share. Apps keep only what is unique to them. Why it exists: [ADR 0001](adr/0001-one-shared-core.md). The voice choices: [ADR 0002](adr/0002-zero-cost-voice-stack.md).

**The rule:** every folder of the same kind looks the same. Read one service and you know them all. Read one web feature and you know them all.

## Layout

```
vietcorners-core/
├── CLAUDE.md                 ← ≤ 60 lines; routes only ("adding a service → services/CLAUDE.md")
├── AGENTS.md                 ← one line: "read CLAUDE.md" (for other AI tools)
├── scripts/                  ← check_pattern.py: the CI check that keeps every folder on its pattern
├── services/                 ← Python. Every service folder has the same files:
│   ├── CLAUDE.md             ←   the pattern every service follows
│   ├── gateway/              ←   Dockerfile, app.py, config.py, CLAUDE.md, tests/
│   └── tts-kokoro/           ←   Dockerfile, app.py, config.py, CLAUDE.md, tests/
├── web/                      ← One TypeScript package, @vietcorners/core. Every feature folder has the same files:
│   ├── CLAUDE.md             ←   the pattern every feature follows
│   ├── client/               ←   index.ts (the public API), CLAUDE.md, *.test.ts
│   ├── shell/
│   ├── transitions/
│   ├── auth/
│   ├── onboarding/
│   └── push/
├── demo/                     ← a tiny Next.js app using the core: the living example, and where UI is checked in a browser
├── deploy/                   ← compose.yaml + Caddyfile, for the one shared VM
├── .claude/skills/new-app/   ← scaffolds a new app the textbook way
└── docs/
    ├── architecture.md       ← this file
    ├── new-app.md            ← "Start a new app in 15 minutes"
    └── adr/
```

Each folder's `CLAUDE.md` is its **contract**: what it does, its inputs and outputs, how to test it. Claude Code loads it automatically when it works in that folder. A **pattern check** in CI fails the build when a folder is missing one of its standard files, or when a link doesn't resolve. That's how the docs stay read and the pattern stays intact.

## Services (Python, one container each)

| Service | Does | CPU-heavy? |
|---|---|---|
| `gateway` | FastAPI that **only forwards requests**: `/llm` (streaming, provider pool), `/stt`, `/tts`; `/voice` (WebSocket) comes with the first voice screen. Checks each app's own sign-in (ADR 0004), quotas, retries, deadlines and logs. | No |
| `tts-kokoro` | Kokoro-82M (ONNX). Live speech first, then the upload-time pre-recording batch. | **Yes** (CPU-capped) |

Every service follows the same pattern:
- `app.py` holds the routes and nothing else.
- `config.py` holds every number, each with the reason for it.
- A `/health` endpoint.
- `restart: unless-stopped`, a fixed CPU limit and fixed ONNX thread counts.

**Rules that keep the gateway from blocking:**
- Async clients only. A test fails if a route calls a blocking client.
- No model ever runs inside the gateway process.

### Provider pool (from VietCorner's `rag/providers.py`, rebuilt here)
- Providers are asked in order of preference.
- **Busy** (429, 5xx, timeout): rest it for 60 s, doubling up to 15 min.
- **Broken** (401, 403, 404): drop it until restart.
- One total deadline covers every attempt.
- **New here:** each provider's daily free limit is known ahead. The gateway meters usage per app and per provider, and switches provider *before* a limit is hit. It writes one daily log line per app and provider with the quota used.

Speech-to-text order: Groq Whisper → Workers AI Whisper.

## Which parts block

| Flow | Heavy? | Where |
|---|---|---|
| `/llm`, `/stt`, quotas, retries | No: network waits | gateway |
| Live word recognition (Read Aloud) | No | the user's phone |
| Kokoro live speech | **Yes** | `tts-kokoro` |
| Kokoro pre-recording | **Yes**, low priority | `tts-kokoro` queue |
| Database | No: network waits | Supabase |

## Resilience

- **One container per capability.** If Kokoro crashes, `/llm` keeps working.
- Health checks and automatic restarts.
- The apps fall back on their own: when the gateway can't speak, the client shows text and uses the phone's voice.
- The shared point of failure is a known risk. See ADR 0001.

## Web package: `@vietcorners/core`

Installed from a git tag. Each feature is imported by its path, such as `@vietcorners/core/shell`.

| Feature | Does |
|---|---|
| `client` | Calls the gateway with timeouts, retry with backoff for weak connections, and structured log lines. Falls back to the phone's own voice, including the iPhone unlock tap. |
| `shell` | `AppShell` with `top`, `canvas` and `bottom` slots. The bars stay fixed and only the canvas scrolls. Handles safe areas, `100dvh`, the on-screen keyboard and pull-to-refresh. Styled through CSS variables only. |
| `transitions` | React's `<ViewTransition>`. Going deeper slides in from the right like an iPhone, going back reverses it, tabs switch without moving. Apps can add named transitions. Only the canvas animates. |
| `navigation` | The back trail, the spare history entry that turns the iPhone's edge swipe into the app's own back, and swipe back with a picture of the previous screen. Ported from VietCorner. |
| `auth` | Built. Google sign-in through Supabase, an email allowlist enforced by the database, and a 400-day session refreshed on every visit. |
| `onboarding` | Built. Install to Home Screen → sign in → allow notifications, with an in-app banner if notifications are declined. |
| `push` | Built. Web Push (VAPID): saves each device a person allows, and `sendPush` delivers one notification to chosen people. |

## Deployment

The gateway and Kokoro run on VietCorner's Oracle VM, the only one there is: Oracle lowered the Always Free Ampere limit in 2026, so a second VM can't be claimed. Kokoro has a hard `cpus: 1.0` limit. The gateway is reached through that VM's Caddy at `gateway.vietcorners.org` (`deploy/CLAUDE.md`). Apps' web servers are hosted elsewhere (Kids OS on Vercel), so the VM's two cores go to AI.

## Migrating VietCorner (later, by the owner)

VietCorner's `services/ai` and web code stay as they are until the owner moves them over, one piece at a time. Its RAG and agent logic stay in VietCorner and call the gateway. Its CPU-heavy models (bge-m3, name removal) can each become a core container following the same pattern.
