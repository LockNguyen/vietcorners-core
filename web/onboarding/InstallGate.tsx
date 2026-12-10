"use client";

import { useEffect, useState, type ReactNode } from "react";
import { deviceOf, isIphone, type Device } from "./device";
import { readFlag, writeFlag } from "./flag";
import { InstallGuide } from "./InstallGuide";
import { useInstallPrompt } from "./useInstallPrompt";

const IN_BROWSER_KEY = "vc-onboarding-in-browser";

type InstallGateProps = {
  appName: string;
  children: ReactNode;
};

// Shows how to install until the app runs from the Home Screen, then its children (the app's sign-in screen).
// The server cannot know how the page was opened, so nothing is drawn until the browser has been asked.
export function InstallGate({ appName, children }: InstallGateProps) {
  const [device, setDevice] = useState<Device | null>(null);
  const [onIphone, setOnIphone] = useState(false);
  const [inBrowser, setInBrowser] = useState(false);
  const { canInstall, installed, install } = useInstallPrompt();

  useEffect(() => {
    // The iPhone's own flag is `navigator.standalone`. Older iOS has only that one, so both are checked.
    const standalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      ("standalone" in navigator && navigator.standalone === true);

    setDevice(deviceOf(navigator.userAgent, standalone, navigator.maxTouchPoints));
    setOnIphone(isIphone(navigator.userAgent, navigator.maxTouchPoints));
    setInBrowser(readFlag(IN_BROWSER_KEY));
  }, []);

  function continueInBrowser() {
    writeFlag(IN_BROWSER_KEY);
    setInBrowser(true);
  }

  if (device === null) return null;
  if (device === "installed" || inBrowser) return children;

  return (
    <InstallGuide
      appName={appName}
      device={device}
      onIphone={onIphone}
      canInstall={canInstall}
      installed={installed}
      onInstall={install}
      onContinueInBrowser={continueInBrowser}
    />
  );
}
