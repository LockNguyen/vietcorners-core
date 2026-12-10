import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { AppShell, shellMetadata, shellViewport } from "@vietcorners/core/shell";
import { NavigationProvider } from "@vietcorners/core/navigation";
import "@vietcorners/core/shell/shell.css";
import "@vietcorners/core/transitions/transitions.css";
import "./demo.css";
import { Tabs } from "./Tabs";
import { TopBar } from "./TopBar";

export const metadata: Metadata = { title: "Core demo", ...shellMetadata };
export const viewport: Viewport = { ...shellViewport };

const screens = { main: ["/"], detours: ["/settings"] };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <NavigationProvider screens={screens}>
          <AppShell top={<TopBar />} bottom={<Tabs />}>
            {children}
          </AppShell>
        </NavigationProvider>
      </body>
    </html>
  );
}
