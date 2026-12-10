"use client";

import { useState } from "react";

// For a browser that cannot install: the address to paste into one that can.
export function CopyAddressButton() {
  const [copied, setCopied] = useState(false);

  async function copyAddress() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
    } catch {
      // Clipboard refused: the address is on screen below the button to select by hand.
    }
  }

  return (
    <>
      <button type="button" className="vc-onboarding-button" onClick={copyAddress}>
        {copied ? "Copied" : "Copy the address"}
      </button>
      <p className="vc-onboarding-address">{window.location.href}</p>
    </>
  );
}
