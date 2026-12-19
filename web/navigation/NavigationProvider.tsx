"use client";

import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import { SCREEN_ID } from "../shell";
import { nextTrail, pathOf, resumedTrail, type Screens, type Trail } from "./rules";
import { copyOf, keepPicture, keepPicturesOf, type ScreenPicture } from "./screenPictures";
import { loadTrail, saveTrail } from "./trailStorage";
import { usePhoneBack, type LeaveGuard } from "./usePhoneBack";

// What the rules (rules.ts) need to remember: the trail of screens opened since the last main one (kept on the
// phone, trailStorage.ts), and where each screen was scrolled to (in memory only: after a reload every screen starts
// at its top). Once, in the root layout, which stays while screens change under it. It also keeps a picture of each
// screen left (screenPictures.ts), for the swipe back to show under the screen, and lets the phone's own back take
// the screen's back step (usePhoneBack.ts).

type Navigation = {
  screens: Screens;
  trail: Trail; // the screens opened since the last main one; the last is on show
  setBackGesture: (goBack: (() => void) | null) => void; // what the phone's own back does on this screen
  leaveGuard: RefObject<LeaveGuard>; // set while the screen asks before it is left (useLeaveGuard)
  stepBack: (href: string) => void; // the next screen, `href`, is a step back (the arrow, the swipe): pops the trail, lands where it was left
  restoreOnArrival: (href: string) => void; // the next screen, `href`, lands where it was left
};

const noScreens: Screens = { main: [], detours: [] };

const NavigationContext = createContext<Navigation>({
  screens: noScreens,
  trail: [],
  setBackGesture: () => {},
  leaveGuard: { current: null },
  stepBack: () => {},
  restoreOnArrival: () => {},
});

export function NavigationProvider({ screens, children }: { screens: Screens; children: ReactNode }) {
  const pathname = usePathname();
  // The first screen alone until the kept trail is read after the first paint: the server cannot read it, and the
  // first paint must match what the server drew.
  const [trail, setTrail] = useState<Trail>(() => nextTrail(screens, [], pathname, "open"));
  const previous = useRef(pathname); // the screen before this one
  const steppingBack = useRef<string | null>(null); // the screen a back step is on its way to
  const positions = useRef(new Map<string, number>()); // the last scroll position of each screen, by path
  const restoring = useRef<string | null>(null); // the screen that is to land where it was left
  const lastTap = useRef<ScreenPicture | null>(null); // the screen as it was at the last tap, in case that tap left it
  const leaveGuard = useRef<LeaveGuard>(null);
  const setBackGesture = usePhoneBack(pathname, leaveGuard);

  useEffect(() => {
    const screen = document.getElementById(SCREEN_ID)!; // the screen scrolls in its own box (the shell's canvas)
    const remember = () => positions.current.set(previous.current, screen.scrollTop);
    // On the way down (capture), before the tap's own link or button changes the screen.
    const copy = () => (lastTap.current = copyOf(screen));
    screen.addEventListener("scroll", remember, { passive: true });
    document.addEventListener("click", copy, { capture: true });
    return () => {
      screen.removeEventListener("scroll", remember);
      document.removeEventListener("click", copy, { capture: true });
    };
  }, []);

  useEffect(() => {
    setTrail(resumedTrail(screens, loadTrail(), location.pathname));
  }, [screens]);

  useEffect(() => {
    saveTrail(trail);
    keepPicturesOf([...trail, "/"]); // Home too: every main screen goes back to it
  }, [trail]);

  // A layout effect: the position is back before the screen is painted, so the slide shows it as it was left.
  // The links that restore pass `scroll={false}`, so Next.js does not move it to the top afterwards.
  useLayoutEffect(() => {
    if (previous.current === pathname) return; // the first screen: its trail is read from storage instead
    const from = previous.current;
    previous.current = pathname;
    const step = steppingBack.current === pathname ? "back" : "open";
    if (step === "open" && lastTap.current) keepPicture(from, lastTap.current); // the screen this tap left
    lastTap.current = null;
    steppingBack.current = null;
    setTrail((current) => nextTrail(screens, current, pathname, step));
    if (restoring.current !== pathname) return;
    restoring.current = null;
    document.getElementById(SCREEN_ID)?.scrollTo(0, positions.current.get(pathname) ?? 0);
  }, [pathname, screens]);

  const restoreOnArrival = useCallback((href: string) => {
    restoring.current = pathOf(href);
  }, []);
  const stepBack = useCallback((href: string) => {
    restoring.current = steppingBack.current = pathOf(href);
  }, []);
  const navigation = useMemo(
    () => ({ screens, trail, setBackGesture, leaveGuard, stepBack, restoreOnArrival }),
    [screens, trail, setBackGesture, stepBack, restoreOnArrival],
  );

  return <NavigationContext value={navigation}>{children}</NavigationContext>;
}

// Everything the step hooks need (steps.ts). Not exported by index.ts.
export function useNavigationState(): Navigation {
  return useContext(NavigationContext);
}

// For the rare screen that must read the trail.
export function useNavigation(): { trail: Trail } {
  const { trail } = useNavigationState();
  return { trail };
}

// For a screen with something to lose (a game in progress): while it is on show, the phone's own back and the swipe
// back call `ask` instead of leaving, and the screen asks first. Its own leave button is a link, so it still leaves.
// `ask` must be a stable function (useCallback).
export function useLeaveGuard(ask: () => void) {
  const { leaveGuard } = useNavigationState();
  useEffect(() => {
    leaveGuard.current = ask;
    return () => {
      leaveGuard.current = null;
    };
  }, [ask, leaveGuard]);
}

// Makes `goBack` what the phone's own back does while this screen is on show (none: the phone's back does nothing).
export function useBackGesture(goBack: (() => void) | null) {
  const { setBackGesture } = useNavigationState();
  useEffect(() => {
    setBackGesture(goBack);
    return () => setBackGesture(null);
  }, [goBack, setBackGesture]);
}
