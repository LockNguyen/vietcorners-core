# auth

## What it does
Sign-in with Google through Supabase Auth. Only emails on an **allowlist** can get in, and a session lasts as long as the browser allows (400 days). It is refreshed on every visit, so someone who uses the app at least once a year never signs in again. Decision: `docs/adr/0003-google-sign-in-with-an-allowlist.md`.

- **The allowlist is enforced by the database, at account creation.** Supabase's *Before User Created* hook (`schema.sql`, `allow_only_invited`) refuses any email not in `allowed_emails`. A stranger never gets an account, and their email is never stored. To remove someone, delete their row **and** their Supabase user (the admin page does both, phase 5). Their refresh token then stops working.
- **The flow is a redirect, never a popup.** Tapping the app's button calls `signInWithGoogle()`, which goes to Supabase, then Google, then back to the app's `/auth/callback`. `handleAuthCallback` swaps the code for a session (PKCE) and sends the person Home. When the hook refused the email, they go back to the sign-in page with `?error=not-invited`.
- **The session is kept** by `refreshSession`, which runs in the app's `proxy.ts` on every page request. It renews an expired token and writes the cookies with `Set-Cookie`. Signed-out visitors go to the sign-in page, and signed-in ones skip it.
- **The server writes the cookie last** (`KeepSignedIn` and `keepSessionRoute`), ported from VietCorner. Safari keeps a cookie written by page script for 7 days at most, and the browser client writes one on its own token renewals. So when the app opens, comes back to the screen, or renews its token, the page asks the server to write the session again with a 400-day `Set-Cookie`.

## Inputs and outputs
**Environment** (each app's `.env.local`; never committed): `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. A missing value throws an error naming it, the first time a client is made (never at build time).

`index.ts` (browser):

| Export | What |
|---|---|
| `browserSupabase()` | The one Supabase client for the browser (made once, then reused) |
| `signInWithGoogle(next?)` | Starts the redirect. `next` is where to land after sign-in. It must be one of the app's own paths, otherwise Home |
| `signOut()` | Signs out **this device only** (`scope: "local"`), then loads the sign-in page |
| `signInErrorOf(searchParams)` | `"not-invited"`, `"failed"` or `null`, read from the sign-in page's address. The app picks the words ("Ask for an invite") |
| `KeepSignedIn` | Draws nothing. Once in the root layout, for signed-in people only |

`server.ts` (`@vietcorners/core/auth/server`):

| Export | What |
|---|---|
| `serverSupabase()` | A Supabase client for Server Components and route handlers, one per request |
| `getSignedInUser()` | `{ id, email }` or `null`, from the session token checked locally (`getClaims`) |
| `refreshSession(request, { signInPath, publicPaths })` | For `proxy.ts`. Returns the response with fresh cookies, or a redirect. `signInPath` and `/auth/callback` are always reachable. `/api/*` is never redirected: a route answers 401 itself |
| `handleAuthCallback(request, { signInPath })` | The `GET` handler of `app/auth/callback/route.ts`. A refused or failed sign-in goes back to `signInPath` with `?error=not-invited` or `?error=failed`. A failure also writes `Sign-in failed: <reason>` to the server log (Supabase's or Google's error, never an email or a code) |
| `keepSessionRoute()` | The `POST` handler of `app/api/auth/session/route.ts`. Answers 204 with `Set-Cookie`, 401 when there is no session, or 500 when Supabase cannot be reached |
| `NOT_INVITED` | `"not-invited"`, the message the hook refuses with, which `handleAuthCallback` recognizes |

**SQL** (`schema.sql`, run once per app's Supabase project): table `allowed_emails (email text primary key, lower case)` with RLS on and a single policy that lets only the hook's role (`supabase_auth_admin`) read it, so only the server and the hook read it. Also the function `allow_only_invited(event jsonb)` and the grants the hook needs.

**No CSS:** the app draws its own sign-in screen around `signInWithGoogle`.

## How to test
- `npm test`: `signInErrorOf` for every case; `next` paths (`/x` is kept; `//evil.com`, `https://…` and `x` all become Home); `handleAuthCallback` redirects for a missing code, a refused email, and another error (Supabase mocked); the demo's migration is an identical copy of `schema.sql` (`scripts/test_demo_migration.py`); `refreshSession` redirects (signed out on a private page → sign-in; signed in on sign-in → Home; `/api/x` never; public paths never).
- **The hook, locally:** `npx supabase start` in `demo/` (Docker) loads `schema.sql` and turns the hook on. Signing up an email that is not allowed is refused with `not-invited`. One that is allowed succeeds.
- **Google, for real:** follow `demo/CLAUDE.md` → Sign-in setup. Then on an iPhone, in the installed demo: sign in, close the app, and reopen it a day later. It should still be signed in. Also try one Family Link account and one school account. Either may be blocked by its admin, which is expected but worth knowing before inviting Kids.

## Pitfalls
- **Never a popup, and never Google's One Tap:** an installed iPhone app has no second window. The redirect leaves the app's scope; iOS shows Google inside the app with a small browser bar, and closes it when the redirect comes back to the app's address. Verify this on a real iPhone.
- **The callback must be an allowed Redirect URL in Supabase** (Authentication → URL Configuration), for every address in use (localhost, the real domain). An address not on the list is silently replaced by the Site URL.
- **`next` is checked before use.** Only a path that starts with one `/` is accepted. Anything else is an open redirect.
- **`getClaims`, not `getSession`, to decide who is signed in on the server:** `getSession` trusts the cookie without checking it.
- **Keep `refreshSession`'s `getClaims` call directly after creating the client.** Anything in between can sign people out at random (Supabase's own warning).
- **The proxy matcher must skip static files** (`_next/static`, `_next/image`, icons (including the `/icon` and `/apple-icon` routes Next generates from `app/icon.tsx` and `app/apple-icon.tsx`), `manifest.webmanifest`, `sw.js`, the Apple touch icon, launch pictures). Otherwise iOS fetches them signed out, gets a redirect, and the Home Screen icon or launch screen is blank.
- **Sign out of this device only.** Supabase's default ends the account's sessions on every device.
- **The hook function is not `security definer`.** It runs as `supabase_auth_admin` with explicit grants (Supabase's advice), and `anon`/`authenticated` cannot call it.
- **Emails are compared in lower case** on both sides: Google may return `Name@Gmail.com`.
