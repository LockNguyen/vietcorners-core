"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { signInErrorOf, signInWithGoogle } from "@vietcorners/core/auth";

const ERROR_WORDS = {
  "not-invited": "This email isn't invited yet. Ask for an invite.",
  failed: "Sign-in didn't work. Try again.",
};

export function SignIn() {
  const errorFromCallback = signInErrorOf(useSearchParams());
  const [startFailed, setStartFailed] = useState(false);
  const error = startFailed ? "failed" : errorFromCallback;

  // Starting can fail before Google is reached (offline, Supabase down): say so, here, instead of doing nothing.
  async function start() {
    try {
      await signInWithGoogle();
    } catch (startError) {
      console.error("starting the Google sign-in failed", startError);
      setStartFailed(true);
    }
  }

  return (
    <div className="demo-page">
      <h2>Core demo</h2>
      {error && <p role="alert">{ERROR_WORDS[error]}</p>}
      <button type="button" onClick={start}>
        Continue with Google
      </button>
    </div>
  );
}
