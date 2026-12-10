import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { shellMetadata, shellViewport } from "@vietcorners/core/shell";
import { KeepSignedIn } from "@vietcorners/core/auth";
import { getSignedInUser } from "@vietcorners/core/auth/server";
import "@vietcorners/core/shell/shell.css";
import "@vietcorners/core/transitions/transitions.css";
import "@vietcorners/core/onboarding/onboarding.css";
import "./demo.css";

export const metadata: Metadata = { title: "Core demo", ...shellMetadata };
export const viewport: Viewport = { ...shellViewport };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const user = await getSignedInUser();

  return (
    <html lang="en">
      <body>
        {user && <KeepSignedIn />}
        {children}
      </body>
    </html>
  );
}
