# push

## What it does
Notifications that reach a phone while the app is closed (Web Push with VAPID). Ported from VietCorner's `push`, keeping only the generic part: saving devices and delivering one notification. The app decides **who** is told and **what** it says.

- **Saving a device:** `KeepPushSubscribed`, once in the root layout for signed-in people, registers the service worker and saves this device's subscription whenever the app opens, comes back to the screen, or notifications become allowed. It never asks for permission itself: the onboarding's `NotificationsGate` does.
- **Sending:** `sendPush(userIds, notification)` on the server reads those people's devices with Supabase's secret key and sends to each. A device the phone has ended (404 or 410) is deleted.
- **The service worker** shows each push and opens its `url` when tapped. It is served at `/sw.js` by a one-line route in the app, so no app copies a file.

## Inputs and outputs
**Environment** (each app's `.env.local` and its host; never committed):

| Name | What |
|---|---|
| `NEXT_PUBLIC_VAPID_PUBLIC_KEY` | The public VAPID key (browser and server) |
| `VAPID_PRIVATE_KEY` | The private VAPID key (server only) |
| `VAPID_SUBJECT` | A contact for the push services: the app's `https://` address or a `mailto:` |
| `SUPABASE_SECRET_KEY` | Supabase → Project Settings → API Keys → a **secret** key (`sb_secret_…`). Server only |

Make the key pair once per app: `npx web-push generate-vapid-keys`. A missing value throws an error naming it when push is used, never at build time.

`index.ts` (browser):

| Export | What |
|---|---|
| `KeepPushSubscribed` | Draws nothing. Once in the root layout, for signed-in people only |
| `type PushNotification` | `{ title, body, url }`: `url` is one of the app's paths |

`server.ts` (`@vietcorners/core/push/server`):

| Export | What |
|---|---|
| `sendPush(userIds, notification)` | Sends to every saved device of those people. Throws only when the devices cannot be read; a failed device is logged and skipped. Callers catch: a notification is never worth failing the action that caused it |
| `serviceWorkerRoute()` | The `GET` handler of `app/sw.js/route.ts`: `export { serviceWorkerRoute as GET } from "@vietcorners/core/push/server";` |

**SQL** (`schema.sql`, run once per app's Supabase project, after `web/auth/schema.sql`): table `push_subscriptions (endpoint, user_id, p256dh, auth)` with RLS on and no policies, and `save_push_subscription(device_endpoint, key_p256dh, key_auth)`, `security definer`, for signed-in people only.

**No CSS:** nothing is drawn.

## How to test
- `npm test`: `sendPush` sends to every device of the people given, deletes an ended one (410) and keeps the rest, keeps a device that failed otherwise, asks nothing for nobody, and names a missing setting; the service worker route serves JavaScript with `no-cache` and both listeners; `KeepPushSubscribed` draws nothing; the VAPID key turns into the right bytes.
- **On a phone, for real:** install the app to the Home Screen (iOS 16.4 or later), allow notifications, then send one with `sendPush` to yourself. It arrives with the app closed, and tapping it opens the page.

## Pitfalls
- **iPhone: only the installed app can get notifications,** not a Safari tab, and only after a tap allowed them.
- **The app's proxy must skip `/sw.js`** (the auth feature's matcher already does), or a signed-out phone gets a redirect instead of the script.
- **Every push must show a notification.** The service worker always does; a silent push makes Safari end the subscription.
- **The secret key bypasses every RLS policy.** It is read only by `sendPush`, on the server, and never put in a `NEXT_PUBLIC_` variable.
- **`web-push` and `@types/web-push` are dependencies, not dev ones:** apps compile the core's TypeScript source, so they need its types too.
- **A shared phone belongs to whoever signed in last:** `save_push_subscription` takes the device over, so notifications follow the person using it.
