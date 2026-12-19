# navigation

## What it does
One set of rules for moving between screens, so every back arrow returns to the screen it was opened from, however the user got there. Ported from VietCorner (`src/lib/navigation.ts`, `src/components/Navigation.tsx`, `src/lib/useSwipeBack.ts`, `src/lib/screenPictures.ts`, and the wiring in `AppTopBar.tsx` / `AppTabs.tsx`), where every rule was settled with the user on real phones.

- **Three kinds of screen**, which the app names:
  - **main**: the bottom bar's tabs, and any screen that should always go back to Home;
  - **detours**: a step aside (Settings), which goes back to where it started;
  - **inner**: everything else.
- **The trail:** the screens opened since the last main screen, oldest first, by path, at most 20. Opening pushes, going back pops, and a main screen starts a new trail. It is kept in `localStorage`, so a reload or a reopened app still goes back the way it came.
- **The browser's history is not the way back.** Every link replaces (`<Link replace>`, `router.replace`), so the phone's back gesture cannot walk through every screen ever visited. One **spare history entry** always sits on top. When the phone's own back (the iPhone's edge swipe, Android's button) uses it up, the screen's own back step runs instead, and a new spare goes on top.
- **Swipe back** (installed app only): a swipe to the right that starts in the left 40% of the screen moves the canvas with the finger. A **picture** of the screen behind (a copy of it as it was left) shows underneath. Let go past 80 px and it slides off and goes back. Otherwise it springs back.
- **Asking before leaving:** a screen with something to lose (a game in progress) calls `useLeaveGuard(ask)`. While it is on show, the phone's own back and the swipe back call `ask` (the screen doesn't move) instead of leaving. The screen's own "Leave" is an ordinary back link, so it still leaves.
- **Scroll:** going back lands where the screen was left. A tab lands at its top, except the tab the trail started from.
- **Directions:**
  - a tab between two main screens: no move;
  - a link on the screen: forward;
  - the back arrow or a swipe: back;
  - the bottom bar into a detour: forward, out of one: back.

## Inputs and outputs
`index.ts` exports:

| Export | What |
|---|---|
| `type Screens` | `{ main: string[]; detours: string[] }`. The app's own lists, passed once to the provider |
| `NavigationProvider({ screens, children })` | Once, in the root layout, around `AppShell`. Holds the trail, scroll positions, the spare entry and the screen pictures |
| `useBackStep(backHref?)` | For the top bar. Returns `undefined` when there is no way back (Home). Otherwise returns `{ href, transitionTypes, onClick }` to spread on `<Link replace scroll={false}>`. It also turns on swipe back and the phone's own back for this screen. `backHref` is where a screen opened cold (from a notification) goes back to |
| `type BackStep` | What `useBackStep` returns: `{ href, transitionTypes, onClick }` |
| `useLeaveGuard(ask)` | While the screen is on show, the phone's back and the swipe back call `ask` (a stable function) instead of leaving |
| `useTabStep(href)` | For each bottom-bar link: `{ transitionTypes, scroll, onClick }` to spread on `<Link replace>` |
| `useOpenStep(href)` | For any other link on a screen: `{ transitionTypes }` (forward, or nothing to the same screen) |
| `useNavigation()` | `{ trail }`, for the rare screen that must read it |
| `nextTrail`, `resumedTrail`, `directionOf`, `backTarget`, `restoresScroll`, `pathOf`, `slideOf` | The pure rules, each taking `screens` where it needs them. Exported for tests and for apps with an unusual case |

- **HTML attribute:** `data-own-swipe` on any element whose sideways swipe is its own (an image viewer, a cropper). Fields and sideways-scrolling strips are recognized without it.
- **Storage key:** `vc-navigation-trail` in `localStorage`.

## How to test
- `npm test`: the pure rules, ported from VietCorner's `navigation.test.ts` with the screens passed in. Also: `NavigationProvider` renders its children, and `useBackStep` gives `undefined` on a main screen with an empty trail.
- In `demo/`: Home → item 3 → "next item" → "next item" → back arrow three times lands on item 3, then Home, at the scroll position it was left at. A tab never slides. Settings (a detour) slides in and back out.
- Swipe back and the phone's own back only work in the **installed** app (Home Screen) on a phone. Check them there.

## Pitfalls
- **Every link must replace, never push.** One pushing link puts the browser's history back in charge, and the phone's back gesture walks through old screens again.
- **A spare entry on every screen, the first included:** a move replaces the entry it lands on (the spare), so each new screen needs its own.
- **Answer the phone's back a moment later (`setTimeout`), not at once:** Next.js answers the same `popstate` by restoring the entry it landed on, which cancelled a back step started alongside it.
- **Restore scroll in a layout effect,** before the screen is painted, so the slide shows the screen as it was left. Back links pass `scroll={false}` so Next.js does not jump to the top afterwards.
- **Copy the screen on every tap** (capture phase, before the link changes the screen). By the time the next screen is known the old one is gone. Only pictures of screens the trail can return to (plus Home) are kept.
- **Swipe back only in the installed app** (`display-mode: standalone`): a browser tab has its own swipe back, and both would go back.
- **After a swipe has carried the screen off,** the back step must not slide again (`alreadySlid`). The screen behind is requested immediately, not after the slide, because waiting left an empty box for most of a second.
- **`touchmove` must be `passive: false`,** or `preventDefault()` may not stop the list from scrolling under the finger.
- The first 10 px decide what the finger is doing: more sideways than down is a swipe back, anything else is a scroll, which is left alone.
- **Reduced motion:** nothing follows the finger. Letting go after a long enough swipe just goes back, slide and all.
- **Storage can be missing or refused** (a private window). The app must work the same without it.
- The first paint must match the server's, so the kept trail is read after the first paint.
