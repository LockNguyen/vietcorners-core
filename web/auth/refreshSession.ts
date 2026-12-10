import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { supabaseConfig } from "./config";

const HOME_PATH = "/";
const CALLBACK_PATH = "/auth/callback";

type RefreshSessionOptions = {
  signInPath: string;
  publicPaths: string[];
};

// For the app's proxy.ts, on every page request: renews an expired token (writing the new cookies), sends signed-out
// visitors to the sign-in page, and signed-in ones away from it.
export async function refreshSession(request: NextRequest, { signInPath, publicPaths }: RefreshSessionOptions) {
  const { url, publishableKey } = supabaseConfig();
  let response = NextResponse.next({ request });

  const supabase = createServerClient(url, publishableKey, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(cookiesToSet, headers) {
        // The request gets the new cookies for this render, the response for the browser.
        cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        cookiesToSet.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        Object.entries(headers).forEach(([name, value]) => response.headers.set(name, value));
      },
    },
  });

  // Nothing may come between creating the client and this call: it renews the token, and anything in between can
  // sign people out at random (Supabase's own warning).
  const { data } = await supabase.auth.getClaims();
  const isSignedIn = data !== null;

  const path = request.nextUrl.pathname;
  const isOpen =
    path === signInPath || path === CALLBACK_PATH || path.startsWith("/api/") || publicPaths.includes(path);

  // `/api/*` is never redirected: fetch() would get a sign-in page where it expects JSON. A route answers 401 itself.
  if (!isSignedIn && !isOpen) return redirect(request, response, signInPath);
  if (isSignedIn && path === signInPath) return redirect(request, response, HOME_PATH);
  return response;
}

// Carries over the cookies a renewal just wrote: a redirect without them would throw the new token away.
function redirect(request: NextRequest, response: NextResponse, path: string) {
  const url = request.nextUrl.clone();
  url.pathname = path;
  url.search = "";

  const redirectResponse = NextResponse.redirect(url);
  response.cookies.getAll().forEach((cookie) => redirectResponse.cookies.set(cookie));
  return redirectResponse;
}
