"use client";

import { useEffect, useState } from "react";
import { NOTIFICATIONS_ASKED_KEY, bannerKindOf, permissionOf, type BannerKind } from "./notifications";
import { readFlag } from "./flag";

// The reminder after "Not now" or a refusal. It never blocks.
export function NotificationsBanner() {
  const [kind, setKind] = useState<BannerKind>("hidden");

  useEffect(() => {
    setKind(bannerKindOf(permissionOf(), readFlag(NOTIFICATIONS_ASKED_KEY)));
  }, []);

  async function turnOn() {
    await Notification.requestPermission();
    setKind(bannerKindOf(permissionOf(), true));
  }

  if (kind === "hidden") return null;

  if (kind === "settings") {
    return (
      <p className="vc-onboarding-banner">
        Notifications are blocked. To turn them on, open your phone's Settings, then Notifications, and choose this app.
      </p>
    );
  }

  return (
    <div className="vc-onboarding-banner">
      <span>Notifications are off.</span>
      <button type="button" className="vc-onboarding-link" onClick={turnOn}>
        Turn on
      </button>
    </div>
  );
}
