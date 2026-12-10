---
status: accepted
---

# One shared core for AI and app infrastructure

Every VietCorners app (VietCorner, Kids OS, the Coach app, future apps) kept rebuilding the same pieces: LLM provider rotation and retries, speech, sign-in, onboarding, push, page transitions and the fixed-bars app layout. We decided to build them once in `vietcorners-core`. AI runs as a **service**: an HTTP gateway any app calls, whatever language the app is written in. App infrastructure ships as **one TypeScript package**, `@vietcorners/core`, installed from a git tag. Apps keep only what is unique to them. VietCorner moves over later, one piece at a time. Its `services/ai` stays untouched until then because it serves real members.

## Considered Options

- **A shared library per language (Python and TypeScript).** Rejected: every change would be made twice.
- **Leave each app with its own copy.** Rejected: that is what we have now, and each fix lands in one app only.

## Consequences

- **No new blocking.** The gateway only forwards requests, and every call it makes waits on the network with async clients. One sync call inside an async route would freeze every app, so the gateway allows none. Models run in their own containers with a hard CPU limit.
- **Traffic does not double where it matters.** Each model runs once per request, as before. The added step is one call between containers on the same machine (about 1 ms). Only audio passes through twice, and voice clips are small.
- **A shared point of failure.** If the gateway goes down, every app loses AI, where today only one would. We limit this with **one container per capability**: if `tts-kokoro` crashes, `/llm` keeps answering. Every container has a health check and restarts on its own.
- **Quotas were always shared.** The free tiers of Groq, Gemini and Cloudflare Workers AI count per account, not per app. The gateway now meters each app and provider against each daily limit and moves to the next provider *before* a limit is hit. Once a day it logs how much of each quota every app used.
