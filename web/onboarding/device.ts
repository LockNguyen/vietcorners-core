// Which install guide fits this phone or computer. Pure, so every case is tested without a phone.

export type Device =
  | "installed" // opened from the Home Screen: nothing to explain
  | "iphoneInApp" // inside Instagram, Facebook, TikTok… on an iPhone: cannot install, so open Safari first
  | "inApp" // the same on any other phone: open a real browser first
  | "iphone" // an iPhone or iPad in Safari
  | "iphoneChrome" // an iPhone or iPad in Chrome, whose Share button is in the address bar
  | "android" // Chrome can show its own Install prompt, or its ⋮ menu
  | "computer"; // anything else

// Links are mostly shared in chat apps, and their built-in browsers name themselves in the user agent.
const IN_APP_BROWSER = /FBAN|FBAV|FB_IAB|Instagram|Messenger|TikTok|musical_ly|BytedanceWebview|Snapchat|Line\/|Zalo/i;

export function deviceOf(userAgent: string, standalone: boolean, maxTouchPoints: number): Device {
  if (standalone) return "installed";
  const iphone = isIphone(userAgent, maxTouchPoints);
  if (IN_APP_BROWSER.test(userAgent)) return iphone ? "iphoneInApp" : "inApp";
  if (iphone) return /CriOS/.test(userAgent) ? "iphoneChrome" : "iphone";
  if (/Android/.test(userAgent)) return "android";
  return "computer";
}

// An iPhone, iPod or iPad. An iPad says "Macintosh" like a Mac, so only its touch screen tells them apart.
function isIphone(userAgent: string, maxTouchPoints: number): boolean {
  return /iPhone|iPod|iPad/.test(userAgent) || (/Macintosh/.test(userAgent) && maxTouchPoints > 1);
}
