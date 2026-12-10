import { isAuthRetryableFetchError, type SupabaseClient } from "@supabase/supabase-js";
import { NextResponse } from "next/server";
import { serverSupabase } from "./serverSupabase";

// Writes the current session back into the sign-in cookies from the server (`Set-Cookie`, 400 days).
//
// Why: Safari keeps a cookie written by page script (`document.cookie`) for 7 days at most, and every such write
// replaces the expiry. The browser client writes the cookie on its own token renewals, so without this the last
// write before someone leaves could be the capped one, and a week away would sign them out.
//
// How: `setSession` with the session already in the cookies makes Supabase save it again, so @supabase/ssr picks
// the cookie names, chunks and options itself. It also asks Supabase about the token (or renews an expired one),
// so a forged or ended session is never written back.
// Returns false when there is no session or Supabase refuses it. Throws when Supabase cannot be reached.
export async function keepSessionCookie(supabase: SupabaseClient): Promise<boolean> {
  // Only read here, never trusted: `setSession` below is what checks it. An expired token is renewed by this read.
  const { data, error: readError } = await supabase.auth.getSession();
  if (readError && isAuthRetryableFetchError(readError)) throw readError;
  if (!data.session) return false;

  const { error } = await supabase.auth.setSession(data.session);
  if (error && isAuthRetryableFetchError(error)) throw error;
  return !error;
}

// The `POST` handler of app/api/auth/session/route.ts.
export async function keepSessionRoute() {
  const supabase = await serverSupabase();

  try {
    if (!(await keepSessionCookie(supabase))) {
      return NextResponse.json({ error: "Not signed in" }, { status: 401 });
    }
    return new NextResponse(null, { status: 204 });
  } catch (error) {
    console.error("rewriting the session cookie failed", error);
    return NextResponse.json({ error: "Could not keep the session" }, { status: 500 });
  }
}
