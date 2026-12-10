import { describe, expect, it } from "vitest";
import { bannerKindOf } from "./notifications";

describe("bannerKindOf", () => {
  it("is hidden before the one-time ask, whatever the phone says", () => {
    expect(bannerKindOf("default", false)).toBe("hidden");
    expect(bannerKindOf("denied", false)).toBe("hidden");
  });

  it("offers Turn on after Not now, while the phone can still ask", () => {
    expect(bannerKindOf("default", true)).toBe("turnOn");
  });

  it("shows the Settings steps after a refusal, which only Settings can undo", () => {
    expect(bannerKindOf("denied", true)).toBe("settings");
  });

  it("is hidden when notifications are on, or when the browser has none", () => {
    expect(bannerKindOf("granted", true)).toBe("hidden");
    expect(bannerKindOf("unsupported", true)).toBe("hidden");
  });
});
