import { NextResponse, type NextRequest } from "next/server";
import { safeNext } from "./nextPath";
import { NOT_INVITED } from "./notInvited";
import { serverSupabase } from "./serverSupabase";

type AuthCallbackOptions = { signInPath: string };

// The `GET` handler of app/auth/callback/route.ts. Google sends the person back here through Supabase.
export async function handleAuthCallback(request: NextRequest, { signInPath }: AuthCallbackOptions) {
  const { searchParams } = request.nextUrl;

  // When the hook refuses an email, Supabase comes back with `error` and `error_description` instead of a `code`.
  if (searchParams.has("error")) {
    const description = searchParams.get("error_description") ?? "";
    if (description.includes(NOT_INVITED)) return backToSignIn(request, signInPath, NOT_INVITED);
    return failed(request, signInPath, `${searchParams.get("error")}: ${description}`);
  }

  const code = searchParams.get("code");
  if (!code) return failed(request, signInPath, "no code in the callback address");

  const supabase = await serverSupabase();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return failed(request, signInPath, `${error.name}: ${error.message}`);

  return NextResponse.redirect(new URL(safeNext(searchParams.get("next")), request.nextUrl.origin));
}

// The person only sees "failed", so the reason goes to the server log, or a failed sign-in can't be diagnosed.
// The reasons are Supabase's and Google's error names and messages: never an email, a code or a token.
function failed(request: NextRequest, signInPath: string, reason: string) {
  console.error(`Sign-in failed: ${reason}`);
  return backToSignIn(request, signInPath, "failed");
}

function backToSignIn(request: NextRequest, signInPath: string, error: string) {
  const url = new URL(signInPath, request.nextUrl.origin);
  url.searchParams.set("error", error);
  return NextResponse.redirect(url);
}
