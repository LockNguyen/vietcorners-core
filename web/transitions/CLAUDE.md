# transitions

## What it does
- Slides screens the way an iPhone pushes and pops pages. **Forward:** the new screen comes in from the right over the old one, which drifts a third to the left and shrinks to 94%. **Back:** the same move reversed. A **tab switch** has no animation (like the iPhone's tab bar).
- Built on React 19.3's `<ViewTransition>` and Next.js 16's `transitionTypes`. A browser without View Transitions simply changes the screen.
- `transitions.css` holds the animations. Apps add their own named transitions (e.g. Kids OS's `enter-world`) with one extra type and their own CSS.
- Ported from VietCorner (`PageSlide.tsx`, `src/lib/slide.ts`, the slide block of `globals.css`).

## Inputs and outputs
`index.ts` exports:

| Export | What |
|---|---|
| `GO_FORWARD` | `["go-forward"]`. Pass as `transitionTypes` on a `<Link>` or to `router.push/replace` when going deeper |
| `GO_BACK` | `["go-back"]`. Same, when going back |
| `ScreenTransition({ children, extraTypes? })` | Wraps the one element that changes between screens (`shell` wraps its canvas with it). Maps `go-forward` → class `slide-forward`, `go-back` → `slide-back`, everything else → no animation. `extraTypes` adds app types, e.g. `{ "enter-world": "enter-world" }` (type → CSS class) |
| `slide(types, change)` | For a change that is not a route change (e.g. a step inside one screen): runs `change` in a transition carrying `types` |

`transitions.css` (imported once in the root layout: `import "@vietcorners/core/transitions/transitions.css"`):

| Variable | Default | What |
|---|---|---|
| `--vc-slide` | `350ms cubic-bezier(0.32, 0.72, 0, 1) both` | The iPhone's own curve and length (175 ms looked too fast) |

## How to test
- `npm test`: `ScreenTransition` renders its children. `slide` runs `change` and adds the types.
- In `demo/`: tap forward and back links at phone and laptop sizes. Forward slides left, back slides right, tabs switch without moving, and the bars never move.

## Pitfalls
- **Wrap the element in the persistent layout, not in each page.** It is then an *update* of one element, which is why the map is on `update`.
- **The page root must not animate.** Otherwise the browser's 250 ms crossfade of the whole page made every move last that long (`::view-transition-*(root) { animation: none }`).
- **Clip the slide's group** (`overflow: clip`): snapshots are drawn above the whole window, so on wide screens the sliding screen showed beside the column.
- **`mix-blend-mode: normal`**: the default blend brightened the overlap.
- **The new screen only slides, it never grows.** Growing from 98% gave the user a headache.
- **`::view-transition { pointer-events: none }`**: taps during a slide reach the live page instead of being lost.
- **Reduced motion** turns every slide off.
- The browser's own back (edge swipe, back button) carries no transition type, so it does not slide.
- Direction is the app's decision, not the router's: a link deeper in the app is `GO_FORWARD`, a back arrow is `GO_BACK`, and tabs pass nothing.
