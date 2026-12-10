# demo

## What it does
- A tiny Next.js 16 app that is the living example of how an app uses `@vietcorners/core`: `NavigationProvider` and `AppShell` with a top bar (back arrow and title) and two tabs, a long Home list, item screens that link to the next item, and a short Settings screen (a detour). It also shows sign-in: a `/welcome` page (install guide, then "Continue with Google"), the signed-in email and Sign out in Settings, and the notifications ask and banner.
- Forward links (Home to an item, an item to the next) slide in, the back arrow slides out, tabs switch without moving. This is where the behavior that tests cannot show (scrolling, bars staying put, slides) is checked in a browser.
- The "new app" guide points here: copy this folder's layout, `next.config.ts` and imports.

## Inputs and outputs
- Inputs: `.env.local` with `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (see `.env.example`), needed to run it, not to build it. Otherwise it is a page to look at. It imports `@vietcorners/core/shell`, `navigation`, `transitions`, `auth`, `auth/server`, `onboarding` and the CSS files, and sets the shell's CSS variables in `app/demo.css`.
- `@vietcorners/core` comes from the parent folder (`"file:.."`), so a change in `web/` shows up here at once.

## How to test
- `npm install` in `demo/`, finish the Sign-in setup below, then `npm run dev` (port 3100).
- Without a Supabase project: `npx supabase start` (Docker) runs the database and its allowlist hook locally. `supabase/seed.sql` allows `allowed@example.com`. `npx supabase status` prints the URL and publishable key for `.env.local`; Google itself cannot be tried locally.
- Open it at phone size and at laptop size. Scroll Home: the bars must not move.
- Home, scroll down, tap item 3, tap "Next item" twice, then the back arrow three times: item 4, item 3, then Home at the scroll position it was left at. Each back slides out.
- Tap Home and Settings: no animation between tabs. Settings (a detour) slides in from Home's tab and out again.
- Reload on an item: the back arrow still goes back the way it came (the trail is kept in `localStorage`).
- Swipe back and the phone's own back only work in the installed app (Home Screen) on a phone.
- On a phone on the same Wi-Fi use `npm run dev -- -H 0.0.0.0` and open `http://<the PC's LAN IP>:3100`.
- `npm run build` must pass with no `.env.local` (CI runs it).

## Pitfalls
- The core ships TypeScript source, so `next.config.ts` must list it in `transpilePackages`.
- Turbopack needs `turbopack.root` set to the parent folder, because the core is symlinked from outside `demo/`.
- Every link must `replace`; one pushing link puts the browser's history back in charge. The step hooks of `navigation` choose the transition types.
- A change to `transitions.css` may need a new browser tab on an iPhone: Safari keeps an open tab's stylesheet.
- `supabase/migrations/20260101000000_auth.sql` is a copy of `web/auth/schema.sql`. Change the schema, then copy it again (a test fails when they differ).
- `/welcome` is outside the `(app)` route group on purpose: it has no bars and no tab bar.

## Sign-in setup
Once per app, in this order. The why: `docs/adr/0003-google-sign-in-with-an-allowlist.md`.

1. Create a Supabase project (free plan).
2. Supabase → SQL Editor: run `web/auth/schema.sql` (the allowlist table and the hook function).
3. Supabase → Authentication → Hooks → Before User Created: choose Postgres, schema `public`, function `allow_only_invited`.
4. Google Cloud console → Google Auth Platform (OAuth consent screen): User type External, set the app name, and keep only the default `email` and `profile` scopes, so Google needs no verification. Add the people to try it as test users, or publish the app.
5. Google Cloud console → Credentials → Create OAuth client → Application type "Web application". Under Authorized redirect URIs add `https://<project-ref>.supabase.co/auth/v1/callback`. Copy the client ID and secret.
6. Supabase → Authentication → Providers → Google: turn it on and paste the client ID and secret.
7. Supabase → Authentication → URL Configuration: set Site URL to the real domain, and add Redirect URLs `http://localhost:3100/auth/callback**` and `https://<the real domain>/auth/callback**` (the `**` lets the `?next=` part through; an address that does not match is silently replaced by the Site URL).
8. Create `demo/.env.local` (or the app's) with `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` from Supabase → Project Settings → API Keys.
9. Add your own email, in lower case, to the allowlist: Table Editor → `allowed_emails` → insert a row.
