"use client";

import { useEffect, useState, type ReactNode } from "react";
import { NOTIFICATIONS_ASKED_KEY, permissionOf } from "./notifications";
import { readFlag, writeFlag } from "./flag";

type NotificationsGateProps = {
  children: ReactNode;
};

// The one-time ask, the first time a signed-in person opens the app. Either answer goes on to the app, and the
// ask is never a full screen again (NotificationsBanner is the reminder). The app shows while the browser is
// being asked, since most visits are not the first.
export function NotificationsGate({ children }: NotificationsGateProps) {
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    setAsking(permissionOf() === "default" && !readFlag(NOTIFICATIONS_ASKED_KEY));
  }, []);

  async function allow() {
    writeFlag(NOTIFICATIONS_ASKED_KEY);
    // Called straight from the tap: iOS ignores it otherwise and never shows its prompt.
    await Notification.requestPermission();
    setAsking(false);
  }

  function notNow() {
    writeFlag(NOTIFICATIONS_ASKED_KEY);
    setAsking(false);
  }

  if (!asking) return children;

  return (
    <section className="vc-onboarding-screen">
      <h1>Turn on notifications</h1>
      <p>Get a message when something new is waiting for you.</p>
      <button type="button" className="vc-onboarding-button" onClick={allow}>
        Allow
      </button>
      <button type="button" className="vc-onboarding-link" onClick={notNow}>
        Not now
      </button>
    </section>
  );
}
