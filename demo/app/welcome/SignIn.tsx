"use client";

import { useSearchParams } from "next/navigation";
import { signInErrorOf, signInWithGoogle } from "@vietcorners/core/auth";

const ERROR_WORDS = {
  "not-invited": "This email isn't invited yet. Ask for an invite.",
  failed: "Sign-in didn't work. Try again.",
};

export function SignIn() {
  const error = signInErrorOf(useSearchParams());

  return (
    <div className="demo-page">
      <h2>Core demo</h2>
      {error && <p role="alert">{ERROR_WORDS[error]}</p>}
      <button type="button" onClick={() => signInWithGoogle()}>
        Continue with Google
      </button>
    </div>
  );
}
