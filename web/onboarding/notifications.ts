// What the phone says about notifications, and what this device has already been asked.

// Remembers on this device that the one-time ask was shown.
export const NOTIFICATIONS_ASKED_KEY = "vc-onboarding-notifications-asked";

export type Permission = "unsupported" | "default" | "granted" | "denied";

// A Safari tab on an iPhone has no `Notification` at all (only the installed app does), so a missing one is
// "unsupported", never a refusal.
export function permissionOf(): Permission {
  if (!("Notification" in window)) return "unsupported";
  return Notification.permission;
}

export type BannerKind = "hidden" | "turnOn" | "settings";

// Before the one-time ask the banner stays away, so the person is not asked twice in a row.
export function bannerKindOf(permission: Permission, asked: boolean): BannerKind {
  if (!asked) return "hidden";
  if (permission === "default") return "turnOn";
  if (permission === "denied") return "settings";
  return "hidden";
}
