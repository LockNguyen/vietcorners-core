"use client";

import { useEffect, useState } from "react";

// Chrome's own install dialog. It is not in TypeScript's DOM types yet.
type InstallPrompt = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

function isInstallPrompt(event: Event): event is InstallPrompt {
  return "prompt" in event && "userChoice" in event;
}

// Chrome offers to install by raising `beforeinstallprompt`, once. It is held (`preventDefault`) so our own button
// can open the dialog later, from a tap: Chrome opens it only then.
export function useInstallPrompt() {
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null);
  const [installed, setInstalled] = useState(false); // installed from this tab, which stays a tab

  useEffect(() => {
    function holdPrompt(event: Event) {
      event.preventDefault();
      if (isInstallPrompt(event)) setPrompt(event);
    }
    function markInstalled() {
      setInstalled(true);
    }

    window.addEventListener("beforeinstallprompt", holdPrompt);
    window.addEventListener("appinstalled", markInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", holdPrompt);
      window.removeEventListener("appinstalled", markInstalled);
    };
  }, []);

  async function install() {
    if (!prompt) return;
    await prompt.prompt();
    // A prompt can be used once, whatever the answer.
    setPrompt(null);
  }

  return { canInstall: prompt !== null, installed, install };
}
