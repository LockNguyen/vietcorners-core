import type { Trail } from "./rules";

// The trail is kept on the phone, so a reload or a reopened app still goes back the way it came.
const TRAIL_KEY = "vc-navigation-trail";

// Both wrapped: storage can be missing or refused (a private window), and the app must work the same without it.
export function loadTrail(): Trail {
  try {
    const kept = JSON.parse(localStorage.getItem(TRAIL_KEY) ?? "[]");
    return Array.isArray(kept) && kept.every((path) => typeof path === "string") ? kept : [];
  } catch {
    return [];
  }
}

export function saveTrail(trail: Trail) {
  try {
    localStorage.setItem(TRAIL_KEY, JSON.stringify(trail));
  } catch {
    // Not kept: the back arrows still work until the app is closed.
  }
}
