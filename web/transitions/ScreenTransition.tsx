"use client";

import { ViewTransition, type ReactNode } from "react";

// Transition type -> CSS class (in transitions.css). Anything else (tabs, refresh) does not move.
const SLIDES = { "go-forward": "slide-forward", "go-back": "slide-back" };

type ScreenTransitionProps = {
  children: ReactNode;
  // App-specific types, e.g. { "enter-world": "enter-world" }, with their own CSS.
  extraTypes?: Record<string, string>;
};

// Wrap the one element that changes between screens. It must sit in the persistent layout, not in each page:
// the screen change is then an *update* of this element, which is why the map is on `update`.
export function ScreenTransition({ children, extraTypes = {} }: ScreenTransitionProps) {
  return (
    <ViewTransition update={{ ...SLIDES, ...extraTypes, default: "none" }} default="none">
      {children}
    </ViewTransition>
  );
}
