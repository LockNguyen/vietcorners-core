import { GO_BACK, GO_FORWARD } from "../transitions";

// The rules for moving between screens. Pure, so they are tested without a screen: `NavigationProvider` remembers
// what these rules need, and the hooks in `steps.ts` ask here instead of each deciding for itself.
//
// Three kinds of screen, which the app names in `Screens`, and a trail (`nextTrail`): the screens opened since the
// last main one, so every back arrow returns to the screen it was opened from, however it got there.
//   main      the bottom bar's tabs, and any screen that should always go back to Home
//   detours   a step aside from the main use (Settings), and back to where it started
//   inner     everything else, opened from one of the two
//
// The browser's history is not used: every link and every move replaces the current entry (`<Link replace>`,
// `router.replace`), so the trail is the only way back. A history of every screen visited lets the phone's own back
// gesture walk through them all, where a main screen should only ever go back to Home, and Home to nothing.
//
// How the screen moves:
//   switch    from one main screen to another by the tab bar: no move, as an iPhone's tab bar
//   forward   into an inner screen or a detour: it comes in from the right
//   back      out of one: it leaves to the right

// The app's own lists of paths, passed once to `NavigationProvider`. `main` must hold the bottom bar's tabs.
export type Screens = { main: string[]; detours: string[] };

export type Direction = "forward" | "back" | "switch";
export type Step = "open" | "back" | "tab"; // what was tapped: a link on the screen, the back arrow or swipe, the bar
// The screens opened since the last main one, oldest first, each by its path; the last is the screen on show.
export type Trail = string[];

// why: a trail only grows by opening screen after screen without ever reaching a main one; twenty steps back is
// more than anyone takes, and the bound keeps what is stored small.
const MAX_TRAIL = 20;

// An address without its query ("/report/people?days=7" -> "/report/people"): screens are told apart by path.
export function pathOf(href: string): string {
  return href.split("?")[0];
}

const under = (path: string, root: string) => path === root || path.startsWith(`${root}/`);

function isMain(screens: Screens, path: string): boolean {
  return screens.main.includes(pathOf(path));
}

// The detour a screen belongs to ("/settings/name" -> "/settings"), or null for the main screens and theirs.
function detourOf(screens: Screens, path: string): string | null {
  return screens.detours.find((root) => under(pathOf(path), root)) ?? null;
}

// The trail once `path` is on show: a stack that pushes and pops, reset by the main screens.
// - A main screen starts a new trail: it is where every way back ends.
// - The screen before the last one: a step back, whichever way it was taken (the arrow, the phone's back, or a
//   save that returns to the list), so it is popped.
// - A back step to a screen the trail does not hold (the screen was opened cold, from a notification or a link):
//   it takes the place of the last one, so the next back arrow does not return to where this one came from.
// - Anything else was opened from the last one: pushed.
export function nextTrail(screens: Screens, trail: Trail, path: string, step: "open" | "back"): Trail {
  const p = pathOf(path);
  if (isMain(screens, p)) return [p];
  if (trail.at(-1) === p) return trail; // the same screen again (a reload, another query)
  if (trail.at(-2) === p) return trail.slice(0, -1);
  if (step === "back") return [...trail.slice(0, -1), p];
  return [...trail, p].slice(-MAX_TRAIL);
}

// The trail an app launch starts with: the one it kept, when it opens on the screen that trail ended on (a reload,
// or the app reopened where it was); otherwise a new one from this screen, so a notification that opens an inner
// screen goes back to that screen's own list, never to wherever the app was last week.
export function resumedTrail(screens: Screens, kept: Trail, path: string): Trail {
  return kept.at(-1) === pathOf(path) ? kept : nextTrail(screens, [], path, "open");
}

// How the screen moves when `step` goes from `from` to `to`, or null when it should not move at all.
// - Between two main screens by the tab bar: switch.
// - A link on the screen opens: forward. The back arrow or swipe: back.
// - The bottom bar: into a detour, forward; anywhere else it leaves an inner screen or a detour behind: back.
export function directionOf(screens: Screens, from: string, to: string, step: Step): Direction | null {
  const [fromPath, toPath] = [pathOf(from), pathOf(to)];
  if (fromPath === toPath) return null;
  if (step === "tab" && isMain(screens, fromPath) && isMain(screens, toPath)) return "switch";
  if (step === "open") return "forward";
  if (step === "back") return "back";
  const toDetour = detourOf(screens, toPath);
  return toDetour && toDetour !== detourOf(screens, fromPath) ? "forward" : "back";
}

// Where the back arrow of `path` leads: the screen it was opened from, when the trail knows it; otherwise the
// screen's own `backHref` (its list, or Home), for a screen opened cold.
// The trail holds paths alone, so when `backHref` names that same screen, it is taken instead: it carries the
// query the screen was left with (a report's period survives a visit to one of its rows).
// A main screen's way back is Home (Home has none), known before the screen has loaded.
// A way back to the screen itself is none: a top bar can then pass one `backHref` (say "/") on every screen, and
// Home still shows no back arrow.
export function backTarget(screens: Screens, path: string, backHref: string | undefined, trail: Trail): string | undefined {
  if (trail.length > 1 && trail.at(-1) === pathOf(path)) {
    const opener = trail.at(-2)!;
    return backHref && pathOf(backHref) === opener ? backHref : opener;
  }
  const target = backHref ?? (isMain(screens, path) && pathOf(path) !== "/" ? "/" : undefined);
  return target && pathOf(target) !== pathOf(path) ? target : undefined;
}

// Whether going to `to` should land where that screen was left, instead of at its top. The back arrow and the
// swipe always do. The bottom bar does only for the main screen the trail started from, when deeper in it (the
// tab it was on); any other tab opens fresh, at its top.
export function restoresScroll(step: Step, to: string, trail: Trail): boolean {
  if (step === "back") return true;
  return step === "tab" && trail.length > 1 && trail[0] === pathOf(to);
}

// The transition types for a direction; none: no movement. A switch between two main screens does not move either:
// with no move there is no picture of the old screen, and the new screen is there at once.
export function slideOf(direction: Direction | null): string[] | undefined {
  if (direction === "forward") return GO_FORWARD;
  if (direction === "back") return GO_BACK;
  return undefined;
}
