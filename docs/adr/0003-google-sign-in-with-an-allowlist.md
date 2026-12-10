# 0003: Google sign-in, with the allowlist enforced by the database

## Context
Kids OS is for a small group invited by the admin. Teens forget passwords, and VietCorner's email links need SMTP set up and a trip to the inbox. Most Kids already have a Google account (school uses one too). The session must last as long as possible: being signed out on an iPhone means installing and signing in all over again. The budget is $0.

## Decision
- **Google through Supabase Auth**, with a redirect (PKCE), never a popup. It is free and already the database's own auth.
- **The allowlist is a table, checked by Supabase's *Before User Created* hook** (free plan, Postgres function). A stranger is refused before an account exists, so no stranger's email is ever stored and no app code can forget the check.
- **The session is VietCorner's proven setup:** cookies of 400 days, renewed by `proxy.ts` on every visit and written last by the server. Supabase refresh tokens never expire unless a time-box is set.

## Consequences
- Each app needs its own Supabase project, a Google OAuth client (free), and three settings (Google provider, Redirect URLs, the hook). They are listed in `demo/CLAUDE.md`.
- Removing someone means deleting their allowlist row and their Supabase user. The admin page does both.
- A Family Link or school account can be blocked by its own admin. Check with one of each before inviting Kids.
- VietCorner keeps its email links. When it migrates to the core, it can keep `refreshSession` and `KeepSignedIn` and add its own sign-in method.
