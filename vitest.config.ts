import { defineConfig } from "vitest/config";

// Tests render components to HTML with react-dom/server, so they need no browser and no DOM library.
// What only a real browser can show (fixed bars, scrolling, animations) is checked in demo/.
export default defineConfig({
  test: {
    environment: "node",
    include: ["web/**/*.test.{ts,tsx}"],
  },
});
