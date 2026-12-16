import { browserSupabase } from "../auth";
import { applicationServerKey } from "./applicationServerKey";
import { vapidPublicKey } from "./config";

// Registers the service worker, subscribes this device (or reuses its subscription) and saves it for the signed-in
// person. Does nothing until notifications are allowed: subscribing would ask, and the ask belongs to onboarding.
export async function saveThisDevice() {
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) return;
  if (Notification.permission !== "granted") return;

  const registration = await navigator.serviceWorker.register("/sw.js");
  const subscription =
    (await registration.pushManager.getSubscription()) ??
    (await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: applicationServerKey(vapidPublicKey()),
    }));

  const { endpoint, keys } = subscription.toJSON();
  if (!endpoint || !keys?.p256dh || !keys.auth) throw new Error("the push subscription has no endpoint or keys");

  const { error } = await browserSupabase().rpc("save_push_subscription", {
    device_endpoint: endpoint,
    key_p256dh: keys.p256dh,
    key_auth: keys.auth,
  });
  if (error) throw error;
}
