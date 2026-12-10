import { browserSupabase } from "./browserSupabase";
import { safeNext } from "./nextPath";

// A redirect, never a popup: an installed iPhone app has no second window to open one in.
export async function signInWithGoogle(next?: string) {
  const callback = new URL("/auth/callback", window.location.origin);
  callback.searchParams.set("next", safeNext(next));

  const { error } = await browserSupabase().auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: callback.toString() },
  });
  if (error) throw error;
}

// This device only: Supabase's default would end the account's sessions on every device.
export async function signOut() {
  const { error } = await browserSupabase().auth.signOut({ scope: "local" });
  if (error) throw error;

  // Home is private, so refreshSession sends a signed-out visitor on to the app's own sign-in page.
  // A full load, so nothing of the signed-in screens stays in memory.
  window.location.assign("/");
}
