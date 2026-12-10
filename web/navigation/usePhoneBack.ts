"use client";

import { useCallback, useEffect, useRef } from "react";

// The phone's own back (the iPhone's swipe from the very edge, Android's back button) is the browser's back button,
// and it would walk into whatever the browser holds before the app: an older address, a page that cannot load. So
// one spare history entry always sits on top of the screen. When the phone's back uses it up, the screen's own back
// step runs instead, the same as the arrow (none on Home), and a new spare goes on top.

// The spare entry: the same address, marked, so the phone's back has something of the app's own to take.
function addSpareEntry() {
  history.pushState({ spare: true }, "", location.href);
}

// Returns `setBackGesture`: what the phone's own back does on the screen on show (null: nothing).
export function usePhoneBack(pathname: string) {
  const backGesture = useRef<(() => void) | null>(null);

  // The phone's back took the spare entry: the screen's own back step instead (it brings a new spare with the next
  // screen, below), or on Home, where there is none, just a new spare. A moment later, not at once: Next.js answers
  // the same event by restoring the entry it landed on, which would cancel a step started alongside it.
  useEffect(() => {
    const onPhoneBack = () => setTimeout(() => (backGesture.current ? backGesture.current() : addSpareEntry()));
    window.addEventListener("popstate", onPhoneBack);
    return () => window.removeEventListener("popstate", onPhoneBack);
  }, []);

  // A spare on top of every screen, the first one included: a move replaces the entry it lands on (the spare), so
  // each new screen needs its own.
  useEffect(() => {
    addSpareEntry();
  }, [pathname]);

  return useCallback((goBack: (() => void) | null) => {
    backGesture.current = goBack;
  }, []);
}
