import { NOT_INVITED } from "./notInvited";

export type SignInError = typeof NOT_INVITED | "failed";

// Reads `?error=` on the sign-in page, which handleAuthCallback sets. The app picks the words.
export function signInErrorOf(searchParams: Pick<URLSearchParams, "get">): SignInError | null {
  const error = searchParams.get("error");

  if (error === null) return null;
  if (error === NOT_INVITED) return NOT_INVITED;
  return "failed";
}
