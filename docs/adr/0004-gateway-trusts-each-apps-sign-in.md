---
status: accepted
---

# 0004: The gateway trusts each app's own sign-in

## Context
The phone talks to the gateway directly: LLM replies stream word by word and audio goes both ways, so a detour through the app's own server would add a hop to every reply. Anything the browser holds is public, so a shared app token in the browser would let anyone use our free quotas. Every app already signs its users in with its own Supabase project, and only invited people get an account (ADR 0003).

## Decision
- **The phone sends the user's Supabase access token** (`Authorization: Bearer …`). The gateway checks its signature against that app's Supabase public keys (`/auth/v1/.well-known/jwks.json`), its issuer, its audience (`authenticated`) and its expiry.
- **Each app is one line of gateway config:** its name and its Supabase address. The issuer in the token tells the gateway which app is calling, so usage is counted per app.
- **The user id in the token** (`sub`) is used only for a per-user rate limit, so one person can't use up a whole day's free quota. It is never logged.

## Consequences
- No secret in any browser, and no extra hop.
- Each Supabase project must sign with asymmetric keys (the default for new projects, and for the local CLI). A project still on a shared HS256 secret has to rotate to signing keys first.
- Server-to-server jobs (pre-recording when content is saved, phase 9) need their own credential: a per-app secret token kept on the app's server. It is added with that job.
- If an app's Supabase is down, its users can't use the gateway. That's acceptable: they couldn't sign in either.
