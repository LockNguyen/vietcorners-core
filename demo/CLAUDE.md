# demo

## What it does
- A tiny Next.js 16 app that is the living example of how an app uses `@vietcorners/core`: `NavigationProvider` and `AppShell` with a top bar (back arrow and title) and two tabs, a long Home list, item screens that link to the next item, and a short Settings screen (a detour).
- Forward links (Home to an item, an item to the next) slide in, the back arrow slides out, tabs switch without moving. This is where the behavior that tests cannot show (scrolling, bars staying put, slides) is checked in a browser.
- The "new app" guide points here: copy this folder's layout, `next.config.ts` and imports.

## Inputs and outputs
- No inputs and no outputs: it is a page to look at. It imports `@vietcorners/core/shell`, `@vietcorners/core/navigation`, `@vietcorners/core/transitions` and the CSS files, and sets the shell's CSS variables in `app/demo.css`.
- `@vietcorners/core` comes from the parent folder (`"file:.."`), so a change in `web/` shows up here at once.

## How to test
- `npm install` in `demo/`, then `npm run dev`.
- Open it at phone size and at laptop size. Scroll Home: the bars must not move.
- Home, scroll down, tap item 3, tap "Next item" twice, then the back arrow three times: item 4, item 3, then Home at the scroll position it was left at. Each back slides out.
- Tap Home and Settings: no animation between tabs. Settings (a detour) slides in from Home's tab and out again.
- Reload on an item: the back arrow still goes back the way it came (the trail is kept in `localStorage`).
- Swipe back and the phone's own back only work in the installed app (Home Screen) on a phone.
- On a phone on the same Wi-Fi use `npm run dev -- -H 0.0.0.0` and open `http://<the PC's LAN IP>:3000`.
- `npm run build` must pass (CI runs it).

## Pitfalls
- The core ships TypeScript source, so `next.config.ts` must list it in `transpilePackages`.
- Turbopack needs `turbopack.root` set to the parent folder, because the core is symlinked from outside `demo/`.
- Every link must `replace`; one pushing link puts the browser's history back in charge. The step hooks of `navigation` choose the transition types.
- A change to `transitions.css` may need a new browser tab on an iPhone: Safari keeps an open tab's stylesheet.
