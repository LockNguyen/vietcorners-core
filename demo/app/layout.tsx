import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { AppShell, shellMetadata, shellViewport } from "@vietcorners/core/shell";
import "@vietcorners/core/shell/shell.css";
import "@vietcorners/core/transitions/transitions.css";
import "./demo.css";

export const metadata: Metadata = { title: "Core demo", ...shellMetadata };
export const viewport: Viewport = { ...shellViewport };

const topBar = <h1 className="demo-title">Core demo</h1>;

// Tabs pass no transitionTypes, so switching between them does not animate.
const bottomBar = (
  <div className="demo-tabs">
    <Link href="/">Home</Link>
    <Link href="/settings">Settings</Link>
  </div>
);

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppShell top={topBar} bottom={bottomBar}>
          {children}
        </AppShell>
      </body>
    </html>
  );
}
