"use client";

import type { Device } from "./device";
import { CopyAddressButton } from "./CopyAddressButton";
import { stepsOf } from "./installSteps";

type InstallGuideProps = {
  appName: string;
  device: Device;
  onIphone: boolean;
  canInstall: boolean;
  installed: boolean;
  onInstall: () => void;
  onContinueInBrowser: () => void;
};

// A title, the numbered steps, and the one button that fits this device.
export function InstallGuide({
  appName,
  device,
  onIphone,
  canInstall,
  installed,
  onInstall,
  onContinueInBrowser,
}: InstallGuideProps) {
  if (installed) {
    return (
      <section className="vc-onboarding-screen">
        <h1>{appName} is installed</h1>
        <p>Open it from your Home Screen.</p>
      </section>
    );
  }

  return (
    <section className="vc-onboarding-screen">
      <h1>Install {appName}</h1>
      <ol className="vc-onboarding-steps">
        {stepsOf(device, canInstall, appName).map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      {device === "android" && canInstall && (
        <button type="button" className="vc-onboarding-button" onClick={onInstall}>
          Install
        </button>
      )}
      {device === "inApp" && onIphone && (
        // `x-safari-https://…` asks iOS to open the page in Safari. Apple does not document it, so the copy button
        // below stays as the way that always works.
        <a className="vc-onboarding-button" href={`x-safari-${window.location.href}`}>
          Open in Safari
        </a>
      )}
      {device === "inApp" && <CopyAddressButton />}
      {device === "computer" && (
        <button type="button" className="vc-onboarding-button" onClick={onContinueInBrowser}>
          Continue in this browser
        </button>
      )}
    </section>
  );
}
