import { serverSupabase } from "./serverSupabase";

export type SignedInUser = { id: string; email: string | undefined };

// `getClaims` checks the token's signature. `getSession` would trust whatever the cookie says.
export async function getSignedInUser(): Promise<SignedInUser | null> {
  const supabase = await serverSupabase();
  const { data } = await supabase.auth.getClaims();

  if (!data) return null;
  return { id: data.claims.sub, email: data.claims.email };
}
