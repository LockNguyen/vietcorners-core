# onboarding

## What it does
Gets a new person from a link to a working app, in a fixed order: **install to the Home Screen → sign in → allow notifications.** It never blocks after that. Ported from VietCorner's `install` and `push` features, keeping only the generic parts (no drawn iPhone, no languages yet).

- **`InstallGate`** shows how to install until the app runs from the Home Screen, then shows its children (the app's sign-in screen). On a phone the installed app is required: it is what lets an iPhone receive notifications and keeps the sign-in apart from the browser's. A computer may skip the guide with "Continue in this browser", which is remembered on that device.
- **The guide fits the device** (`deviceOf`):
  - **iPhone / iPad Safari:** Share (inside ••• on iOS 26), then "Add to Home Screen", then "Add".
  - **Chrome on an iPhone:** Share in the address bar, then "Add to Home Screen".
  - **An app's own browser** (Instagram, Facebook, Messenger, TikTok, Snapchat, Line, Zalo): it cannot install, so the guide shows "Open in Safari / your browser" and a button that copies the address.
  - **Android with Chrome's install prompt:** one "Install" button. **Android without it:** ⋮, then "Install app" or "Add to Home screen".
  - **Computer:** "Open this address on your phone", plus "Continue in this browser".
- **`NotificationsGate`** asks once, the first time a signed-in person opens the installed app: one screen, "Turn on notifications", with **Allow** and **Not now**. Allow calls `Notification.requestPermission()` from the tap. Either answer goes on to the app and is never asked as a full screen again.
- **`NotificationsBanner`** is the reminder after a "Not now" or a refusal. It is a small banner that never blocks: "Turn on" when the phone can still ask, and the Settings steps when it was refused.
- Subscribing for push and sending is `web/push` (`KeepPushSubscribed`, `sendPush`). This feature only gets the permission.

## Inputs and outputs
`index.ts`:

| Export | What |
|---|---|
| `type Device` | `"installed" \| "iphoneInApp" \| "inApp" \| "iphone" \| "iphoneChrome" \| "android" \| "computer"` |
| `deviceOf(userAgent, standalone, maxTouchPoints)` | Pure. Which guide fits. An iPad reports itself as a Mac, so only touch points tell them apart |
| `InstallGate({ appName, children })` | Client. Draws nothing until mounted, since the server cannot know how the page was opened |
| `NotificationsGate({ children })` | Client. The one-time ask, then `children` |
| `NotificationsBanner()` | Client. Nothing when notifications are on, when the browser has none (a browser tab on an iPhone), or before the one-time ask |

Device storage (`localStorage`, each read wrapped, since storage can be refused): `vc-onboarding-in-browser` (a computer chose the browser), `vc-onboarding-notifications-asked`.

CSS (`onboarding.css`, export `./onboarding/onboarding.css`): `--vc-onboarding-accent` (buttons, default `#2563eb`), `--vc-onboarding-text` (`#111`), `--vc-onboarding-muted` (`#666`), `--vc-onboarding-banner-background` (`#fef3c7`).

## How to test
- `npm test`: `deviceOf` for each device (port VietCorner's `device.test.ts` cases); `InstallGate` renders nothing on the server; `NotificationsBanner` renders nothing on the server.
- In `demo/` in a desktop browser: the computer guide, then "Continue in this browser", then the sign-in screen. In the pane at mobile size with an iPhone user agent: the iPhone steps.
- **On a real iPhone:** open the demo in Safari (the guide), add it to the Home Screen, open it (sign-in), sign in, and the notifications ask appears. Tap Allow and the iPhone's own prompt shows. Also try "Not now": the banner appears and the app works.

## Pitfalls
- **`requestPermission` only from a tap.** iOS ignores it otherwise and never shows its prompt.
- **On an iPhone, notifications exist only in the installed app** (iOS 16.4+). In a Safari tab, `Notification` is undefined. Check for it, and never treat its absence as a refusal.
- **A refusal is final for the page:** after "denied", `requestPermission` returns "denied" at once without asking. Only the phone's Settings can change it, so the banner shows those steps, not a button.
- **Installed is `display-mode: standalone` or the iPhone's `navigator.standalone`.** Check both: older iOS only has the second.
- **Hold Chrome's `beforeinstallprompt`** (`preventDefault`, keep the event) and call `prompt()` only from a tap. It fires once, possibly before React mounts, so listen as early as the component allows, and fall back to the ⋮ steps.
- **No page can tap "Add to Home Screen" for the person.** The guide can only point.
- **Never ask for notifications before sign-in.** The ask belongs to the person, and a signed-out tap would be wasted when they come back as someone else.
