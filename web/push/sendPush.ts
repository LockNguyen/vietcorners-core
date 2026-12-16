import { createClient } from "@supabase/supabase-js";
import webpush from "web-push";
import { sendConfig } from "./config";
import type { PushNotification } from "./types";

// Sends one notification to every saved device of the given people. The app decides who and what; this only delivers.
// Uses Supabase's secret key, because the table (rightly) shows no one else's devices to a signed-in person.
// Best-effort: a device that fails is logged and skipped, so one dead phone never stops the others.
export async function sendPush(userIds: string[], notification: PushNotification) {
  if (userIds.length === 0) return;

  const { supabaseUrl, secretKey, publicKey, privateKey, subject } = sendConfig();
  const supabase = createClient(supabaseUrl, secretKey, { auth: { persistSession: false } });

  const { data: devices, error } = await supabase
    .from("push_subscriptions")
    .select("endpoint, p256dh, auth")
    .in("user_id", userIds);
  if (error) throw error;

  const payload = JSON.stringify(notification);
  const options = { vapidDetails: { subject, publicKey, privateKey } };

  await Promise.all(
    devices.map(async ({ endpoint, p256dh, auth }) => {
      try {
        await webpush.sendNotification({ endpoint, keys: { p256dh, auth } }, payload, options);
      } catch (sendError) {
        const status = sendError instanceof webpush.WebPushError ? sendError.statusCode : null;
        // 404 and 410: the phone ended this subscription (app deleted, notifications turned off). Forget it.
        if (status === 404 || status === 410) {
          const { error: deleteError } = await supabase.from("push_subscriptions").delete().eq("endpoint", endpoint);
          if (deleteError) console.error("forgetting an ended push subscription failed", deleteError);
        } else {
          console.error(`sending a push notification failed with status ${status}`, sendError);
        }
      }
    }),
  );
}
