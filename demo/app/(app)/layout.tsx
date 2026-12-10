import type { ReactNode } from "react";
import { AppShell } from "@vietcorners/core/shell";
import { NavigationProvider } from "@vietcorners/core/navigation";
import { NotificationsGate } from "@vietcorners/core/onboarding";
import { Tabs } from "./Tabs";
import { TopBar } from "./TopBar";

const screens = { main: ["/"], detours: ["/settings"] };

// The signed-in app. The welcome page lives outside this folder, so it has no bars.
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <NavigationProvider screens={screens}>
      <AppShell top={<TopBar />} bottom={<Tabs />}>
        <NotificationsGate>{children}</NotificationsGate>
      </AppShell>
    </NavigationProvider>
  );
}
