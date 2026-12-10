import type { ReactNode } from "react";
import { ScreenTransition } from "../transitions";
import { SCREEN_ID } from "./metadata";

type AppShellProps = {
  top?: ReactNode;
  bottom?: ReactNode;
  // App-specific screen transitions (type -> CSS class), handed to `ScreenTransition`'s `extraTypes`.
  extraTransitions?: Record<string, string>;
  children: ReactNode;
};

// The bars are in the flow, not fixed, so the canvas ends where the bottom bar begins and a slide never draws
// over a bar. The canvas is the only thing that scrolls.
export function AppShell({ top, bottom, extraTransitions, children }: AppShellProps) {
  return (
    <div className="vc-shell">
      {top && <header className="vc-shell-top">{top}</header>}
      <ScreenTransition extraTypes={extraTransitions}>
        <main id={SCREEN_ID} className="vc-shell-canvas">
          {children}
        </main>
      </ScreenTransition>
      {bottom && <nav className="vc-shell-bottom">{bottom}</nav>}
    </div>
  );
}
