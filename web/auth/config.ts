// Each variable is written out as `process.env.NEXT_PUBLIC_…` in full: Next replaces exactly that text with the
// value when it builds the browser code, so a loop over names or a `process.env[name]` would stay empty there.
// It is a function, not a constant, so a missing value fails when a client is made, never when the app builds.
export function supabaseConfig() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const publishableKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

  if (!url) throw new Error("NEXT_PUBLIC_SUPABASE_URL is not set. Add it to .env.local.");
  if (!publishableKey) throw new Error("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY is not set. Add it to .env.local.");

  return { url, publishableKey };
}
