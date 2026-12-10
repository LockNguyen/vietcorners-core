"use client";

import { signOut } from "@vietcorners/core/auth";

export function SignOutButton() {
  return (
    <button type="button" onClick={() => signOut()}>
      Sign out
    </button>
  );
}
