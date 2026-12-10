import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { supabaseConfig } from "./config";

// For Server Components and route handlers. Make a new one for every request: it holds this request's cookies.
export async function serverSupabase() {
  // Reading the cookies first marks the page as made per request. At build time it stops here, before the
  // settings are read, so the build needs no Supabase values.
  const cookieStore = await cookies();
  const { url, publishableKey } = supabaseConfig();

  return createServerClient(url, publishableKey, {
    cookies: {
      getAll: () => cookieStore.getAll(),
      setAll(cookiesToSet) {
        try {
          cookiesToSet.forEach(({ name, value, options }) => cookieStore.set(name, value, options));
        } catch {
          // A Server Component cannot write cookies. That is fine: refreshSession in proxy.ts writes them.
        }
      },
    },
  });
}
