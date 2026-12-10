# demo

## What it does
- A tiny Next.js 16 app that is the living example of how an app uses `@vietcorners/core`: `AppShell` with a top bar and two tab links, a long Home list, a detail screen and a short Settings screen.
- Forward links (Home to an item) slide in, the back link slides out, tabs switch without moving. This is where the behavior that tests cannot show (scrolling, bars staying put, slides) is checked in a browser.
- The "new app" guide points here: copy this folder's layout, `next.config.ts` and imports.

## Inputs and outputs
- No inputs and no outputs: it is a page to look at. It imports `@vietcorners/core/shell`, `@vietcorners/core/transitions` and their two CSS files, and sets the shell's CSS variables in `app/demo.css`.
- `@vietcorners/core` comes from the parent folder (`"file:.."`), so a change in `web/` shows up here at once.

## How to test
- `npm install` in `demo/`, then `npm run dev`.
- Open it at phone size and at laptop size. Scroll Home: the bars must not move. Tap a row: it slides in from the right. Tap Back: it slides out. Tap Home and Settings: no animation.
- On a phone on the same Wi-Fi use `npm run dev -- -H 0.0.0.0` and open `http://<the PC's LAN IP>:3000`.
- `npm run build` must pass (CI runs it).

## Pitfalls
- The core ships TypeScript source, so `next.config.ts` must list it in `transpilePackages`.
- Turbopack needs `turbopack.root` set to the parent folder, because the core is symlinked from outside `demo/`.
- Tabs pass no `transitionTypes`; only links deeper into the app use `GO_FORWARD` and back arrows `GO_BACK`.
- A change to `transitions.css` may need a new browser tab on an iPhone: Safari keeps an open tab's stylesheet.
