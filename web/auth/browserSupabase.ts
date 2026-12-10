import { createBrowserClient } from "@supabase/ssr";
import { supabaseConfig } from "./config";

// The browser client keeps its session in cookies, so the server sees the same session. In the browser
// `createBrowserClient` hands back the same client on every call, so this is the one client of the page.
// Its cookies last 400 days by default, which is what the contract promises.
export function browserSupabase() {
  const { url, publishableKey } = supabaseConfig();
  return createBrowserClient(url, publishableKey);
}
