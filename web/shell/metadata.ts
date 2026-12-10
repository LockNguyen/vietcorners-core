// The id of the canvas, the one box that scrolls (for scroll restoration and, later, swipe back).
export const SCREEN_ID = "vc-screen";

// Plain objects, so this package needs no import from next. An app spreads them into its own `metadata` and `viewport`.
export const shellMetadata = {
  // "black-translucent" puts the page under the status bar, which is why the top bar pads by the safe area.
  appleWebApp: { capable: true, statusBarStyle: "black-translucent" },
  // Next.js writes only the newer `mobile-web-app-capable`; iOS shows launch pictures only with Apple's own tag.
  other: { "apple-mobile-web-app-capable": "yes" },
} as const;

// "cover" is what makes env(safe-area-inset-*) non-zero.
export const shellViewport = { viewportFit: "cover" } as const;
