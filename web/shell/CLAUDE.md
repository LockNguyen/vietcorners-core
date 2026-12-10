# shell

## What it does
- `AppShell` is the frame of an installed phone app: a top bar and a bottom bar that never move, and one canvas between them that is the **only** thing that scrolls.
- `shell.css` holds the page-wide rules that make a web page behave like an installed app on an iPhone.
- `shellMetadata` and `shellViewport` are the head tags the frame needs, so an app spreads them into its Next.js `metadata` and `viewport` instead of rediscovering them.
- The canvas is wrapped in `transitions`' `ScreenTransition`, so screens slide inside it while the bars stay still.
- Ported from VietCorner (`src/app/layout.tsx`, `globals.css`, `PageSlide.tsx`), where every rule below was learned on real iPhones.

```
<div class="vc-shell">                 full height (100dvh), a centered column, flex column
  <header class="vc-shell-top">        in the flow, does not shrink, padding-top = the status bar's safe area
  <ScreenTransition>
    <main id="vc-screen" class="vc-shell-canvas">   flex: 1, min-height: 0, overflow-y: auto, opaque
  <nav class="vc-shell-bottom">        in the flow, does not shrink, padding-bottom = the home indicator's safe area
```

## Inputs and outputs
`index.ts` exports:

| Export | What |
|---|---|
| `AppShell({ top?, bottom?, extraTransitions?, children })` | The frame. `top` and `bottom` are any React nodes; when left out, that bar is not rendered. `children` go in the canvas. `extraTransitions` is the app's own screen transitions as `{ type: cssClass }` (e.g. `{ "enter-world": "enter-world" }`), passed on to `ScreenTransition`'s `extraTypes`. |
| `SCREEN_ID` | `"vc-screen"`, the canvas's id (for scroll restoration and, later, swipe back) |
| `shellMetadata` | `{ appleWebApp: { capable: true, statusBarStyle: "black-translucent" }, other: { "apple-mobile-web-app-capable": "yes" } }` |
| `shellViewport` | `{ viewportFit: "cover" }` |

`shell.css` (the app imports it once in its root layout: `import "@vietcorners/core/shell/shell.css"`). CSS variables, each with a default:

| Variable | Default | What |
|---|---|---|
| `--vc-shell-max-width` | `480px` | Width of the column on wide screens |
| `--vc-shell-backdrop` | `#000` | `html` background: what shows if anything ever fails. Set it to the top bar's color |
| `--vc-shell-top-background` | `transparent` | Top bar background |
| `--vc-shell-bottom-background` | `transparent` | Bottom bar background |
| `--vc-shell-canvas-background` | `#fff` | Canvas background. Must be opaque, or both screens show during a slide |

## How to test
- `npm test` renders `AppShell` to HTML: bars present only when given, children inside `#vc-screen`.
- In a browser: `demo/` (see `demo/CLAUDE.md`) at phone and laptop sizes. The bars must not move when the canvas scrolls or a screen slides.

## Pitfalls
- **The canvas scrolls, never the body.** When the whole page scrolled, the slide's snapshot was a list's length tall: opening a card far down showed the list's top.
- **Bars are in the flow, not `position: fixed`.** The canvas then ends where the bottom bar begins, so it needs no padding to keep content from hiding under the bar, and a slide never draws over a bar (VietCorner's fixed tab bar needed a `view-transition-name` to stay on top).
- **The page-wide rules in `shell.css`, and why:**
  - `overflow-x: clip` on `html` and `body`: one element wider than the screen made the iPhone shrink the whole page, leaving a strip at the side and letting it slide sideways.
  - `overscroll-behavior: none`: pulling down dragged the top bar away from the top.
  - `touch-action: pan-y` on `body`: a finger scrolls up and down only. No sideways pan, no pinch zoom of the whole app. A sideways-scrolling strip keeps its own swipe.
  - `html { min-height: calc(100% + env(safe-area-inset-top)) }`: with `black-translucent`, an installed iPhone app laid out a short page as if the status bar took space, so the bottom bar sat a status bar's height too high on every cold start.
- `black-translucent` puts the page under the status bar. That is why the top bar pads by `env(safe-area-inset-top)`.
- `viewportFit: "cover"` is what makes `env(safe-area-inset-*)` non-zero.
- Spacing is in `px`, so the phone's bigger-text setting grows text, not the bars.
- Never put a text field in a bottom sheet: iOS scrolls the page up for the keyboard while the sheet lifts too, and the sheet goes off the top. Give writing its own screen with the field at the top.
- No app colors or app content live here. Apps style the frame through the variables above.
