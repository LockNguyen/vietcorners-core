"use client";

import { useEffect } from "react";
import { saveThisDevice } from "./saveThisDevice";

// Saves this device's push subscription when the app opens, each time it comes back to the screen, and as soon as
// notifications are allowed. Phones replace subscriptions now and then, so saving again keeps the server's copy
// current. Draws nothing. Once in the root layout, for signed-in people only.
export function KeepPushSubscribed() {
  useEffect(() => {
    // A failure (offline, an unsupported browser) is harmless: it is tried again at the next opening.
    async function saveAndLog() {
      try {
        await saveThisDevice();
      } catch (error) {
        console.error("saving this device for notifications failed", error);
      }
    }
    function saveWhenVisible() {
      if (document.visibilityState === "visible") saveAndLog();
    }

    saveAndLog();
    document.addEventListener("visibilitychange", saveWhenVisible);

    // The onboarding's "Allow" changes the permission while the app is open; save at once instead of at the next
    // opening. Older Safari has no permission events, and then the next opening does it.
    let permission: PermissionStatus | null = null;
    navigator.permissions
      ?.query({ name: "notifications" })
      .then((status) => {
        permission = status;
        status.addEventListener("change", saveAndLog);
      })
      .catch((error) => console.error("watching the notifications permission failed", error));

    return () => {
      document.removeEventListener("visibilitychange", saveWhenVisible);
      permission?.removeEventListener("change", saveAndLog);
    };
  }, []);

  return null;
}
