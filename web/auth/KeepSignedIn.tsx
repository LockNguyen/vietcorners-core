"use client";

import { useEffect } from "react";
import { browserSupabase } from "./browserSupabase";

// Has the server write the sign-in cookie last (see keepSession.ts for why): when the app opens, each time it comes
// back to the screen, and right after the browser renews its token itself. Draws nothing.
export function KeepSignedIn() {
  useEffect(() => {
    // A failure (offline, a deploy) is harmless: the cookie is written again at the next opening. So it is logged,
    // and nothing else happens.
    async function keepAndLog() {
      try {
        const response = await fetch("/api/auth/session", { method: "POST" });
        if (!response.ok) console.error(`keeping the sign-in cookie failed with status ${response.status}`);
      } catch (error) {
        console.error("keeping the sign-in cookie failed", error);
      }
    }
    function keepWhenVisible() {
      if (document.visibilityState === "visible") keepAndLog();
    }

    keepAndLog();
    document.addEventListener("visibilitychange", keepWhenVisible);
    const { data } = browserSupabase().auth.onAuthStateChange((event) => {
      if (event === "TOKEN_REFRESHED") keepAndLog();
    });

    return () => {
      document.removeEventListener("visibilitychange", keepWhenVisible);
      data.subscription.unsubscribe();
    };
  }, []);

  return null;
}
