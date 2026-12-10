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
    return backToSignIn(request, signInPath, description.includes(NOT_INVITED) ? NOT_INVITED : "failed");
  }

  const code = searchParams.get("code");
  if (!code) return backToSignIn(request, signInPath, "failed");

  const supabase = await serverSupabase();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) return backToSignIn(request, signInPath, "failed");

  return NextResponse.redirect(new URL(safeNext(searchParams.get("next")), request.nextUrl.origin));
}

function backToSignIn(request: NextRequest, signInPath: string, error: string) {
  const url = new URL(signInPath, request.nextUrl.origin);
  url.searchParams.set("error", error);
  return NextResponse.redirect(url);
}
