import type { Device } from "./device";

// The numbered steps of the guide, in the words the phone itself uses.
export function stepsOf(device: Device, canInstall: boolean, appName: string): string[] {
  const openFromHome = `Open ${appName} from your Home Screen.`;

  switch (device) {
    case "iphone":
      return [
        "Tap the Share button in Safari. On iOS 26 it is inside the ••• button.",
        "Tap “Add to Home Screen”.",
        "Tap “Add”.",
        openFromHome,
      ];
    case "iphoneChrome":
      return ["Tap the Share button in the address bar.", "Tap “Add to Home Screen”.", "Tap “Add”.", openFromHome];
    case "iphoneInApp":
      return [
        "This browser cannot install apps. Open this page in Safari with the button below.",
        "If Safari does not open, copy the address and paste it into Safari's address bar.",
      ];
    case "inApp":
      return [
        "This browser cannot install apps. Open this page in Chrome.",
        "Copy the address with the button below, then paste it into Chrome's address bar.",
      ];
    case "android":
      if (canInstall) return ["Tap “Install” below.", "Tap “Install” again to confirm.", openFromHome];
      return [
        "Tap ⋮ at the top right of Chrome.",
        "Tap “Install app” or “Add to Home screen”.",
        "Tap “Install”.",
        openFromHome,
      ];
    case "computer":
      return ["Open this address on your phone.", "Follow the steps there to add the app to your Home Screen."];
    case "installed":
      return [];
  }
}
