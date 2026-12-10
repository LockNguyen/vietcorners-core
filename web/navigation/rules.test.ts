import { describe, expect, it } from "vitest";
import { GO_BACK, GO_FORWARD } from "../transitions";
import { backTarget, directionOf, nextTrail, restoresScroll, resumedTrail, slideOf, type Screens } from "./rules";

const screens: Screens = {
  main: ["/", "/events", "/prayer", "/groups", "/admin", "/staff"],
  detours: ["/assistant", "/settings"],
};

describe("how the screen moves", () => {
  it("switches between two main screens only from the tab bar", () => {
    expect(directionOf(screens, "/events", "/groups", "tab")).toBe("switch");
    expect(directionOf(screens, "/groups", "/admin", "tab")).toBe("switch");
  });

  it("slides a main screen in from a Home tile, and out by its back arrow", () => {
    expect(directionOf(screens, "/", "/staff", "open")).toBe("forward");
    expect(directionOf(screens, "/staff", "/", "back")).toBe("back");
  });

  it("slides an inner screen in when opened, and out by its back arrow", () => {
    expect(directionOf(screens, "/groups", "/groups/7/about", "open")).toBe("forward");
    expect(directionOf(screens, "/groups/7/about", "/groups", "back")).toBe("back");
    expect(directionOf(screens, "/events/new", "/events/manage", "back")).toBe("back");
  });

  it("slides a detour in, and away again whichever tab is tapped", () => {
    expect(directionOf(screens, "/groups", "/settings", "open")).toBe("forward");
    expect(directionOf(screens, "/settings", "/groups", "tab")).toBe("back");
    expect(directionOf(screens, "/settings/name", "/events", "tab")).toBe("back");
    expect(directionOf(screens, "/settings", "/assistant", "open")).toBe("forward"); // one detour to another
  });

  it("slides Admin's own inner screens like any other", () => {
    expect(directionOf(screens, "/admin", "/admin/people/1", "open")).toBe("forward");
    expect(directionOf(screens, "/admin/people/1", "/admin", "tab")).toBe("back");
  });

  it("slides an inner screen away when the bar opens a main screen", () => {
    expect(directionOf(screens, "/groups/7/about", "/groups", "tab")).toBe("back");
    expect(directionOf(screens, "/groups/7/about", "/events", "tab")).toBe("back");
  });

  it("knows a detour by its path, not by a prefix of it", () => {
    expect(directionOf(screens, "/groups", "/settings/name", "tab")).toBe("forward");
    expect(directionOf(screens, "/groups", "/settingsx", "tab")).toBe("back");
  });

  it("does not move for the screen already open", () => {
    expect(directionOf(screens, "/events", "/events", "tab")).toBeNull();
    expect(directionOf(screens, "/admin/analytics", "/admin/analytics?days=7", "tab")).toBeNull();
  });
});

describe("the trail of screens", () => {
  // Follows a list of moves from a fresh start, as the app does.
  const walk = (...moves: [string, "open" | "back"][]) => moves.reduce((trail, [path, step]) => nextTrail(screens, trail, path, step), [] as string[]);

  it("starts again at every main screen", () => {
    expect(walk(["/prayer", "open"], ["/prayer/new", "open"], ["/events", "open"])).toEqual(["/events"]);
  });

  it("pushes what is opened and pops on the way back: Prayer → new → assistant → back → back ", () => {
    const atAssistant = walk(["/prayer", "open"], ["/prayer/new", "open"], ["/assistant", "open"]);
    expect(atAssistant).toEqual(["/prayer", "/prayer/new", "/assistant"]);
    const backAtNew = nextTrail(screens, atAssistant, "/prayer/new", "back");
    expect(backTarget(screens, "/prayer/new", "/prayer", backAtNew)).toBe("/prayer");
  });

  it("pops for a move to the screen before, however it was made (a save that returns to the list)", () => {
    const atEditor = walk(["/admin", "open"], ["/admin/translations", "open"], ["/admin/translations/1", "open"]);
    expect(nextTrail(screens, atEditor, "/admin/translations", "open")).toEqual(["/admin", "/admin/translations"]);
  });

  it("goes back to a report with the period it was left at, which only the page's backHref knows", () => {
    const atPerson = walk(["/admin", "open"], ["/admin/analytics/people?days=30", "open"], ["/admin/analytics/people/9?days=30", "open"]);
    expect(backTarget(screens, "/admin/analytics/people/9", "/admin/analytics/people?days=30", atPerson)).toBe("/admin/analytics/people?days=30");
    // A backHref to another screen does not override where the person really came from.
    expect(backTarget(screens, "/admin/analytics/people/9", "/admin", atPerson)).toBe("/admin/analytics/people");
  });

  it("replaces the last screen on a back step the trail cannot pop (a screen opened cold)", () => {
    const cold = walk(["/groups/7/photos", "open"], ["/groups/7/about", "back"]);
    expect(cold).toEqual(["/groups/7/about"]);
    expect(backTarget(screens, "/groups/7/about", "/groups", cold)).toBe("/groups");
  });

  it("keeps the same screen once, and at most twenty", () => {
    expect(walk(["/groups", "open"], ["/groups/7/about", "open"], ["/groups/7/about?x=1", "open"])).toEqual(["/groups", "/groups/7/about"]);
    const long = Array.from({ length: 30 }, (_, i) => [`/groups/${i}/about`, "open"] as [string, "open"]);
    expect(walk(...long)).toHaveLength(20);
  });

  it("resumes the kept trail only on the screen it ended on", () => {
    expect(resumedTrail(screens, ["/events", "/groups/7/about"], "/groups/7/about")).toEqual(["/events", "/groups/7/about"]);
    expect(resumedTrail(screens, ["/events", "/groups/7/about"], "/events/3")).toEqual(["/events/3"]); // from a notification
  });
});

describe("where the back arrow leads", () => {
  it("to the screen it was opened from: a group from the Events card, Settings from a group", () => {
    expect(backTarget(screens, "/groups/7/about", "/groups", ["/events", "/groups/7/about"])).toBe("/events");
    expect(backTarget(screens, "/settings", "/", ["/groups", "/groups/3/about", "/settings"])).toBe("/groups/3/about");
  });

  it("to the screen's own back address when the trail does not know where it came from", () => {
    expect(backTarget(screens, "/assistant", "/", ["/assistant"])).toBe("/");
    expect(backTarget(screens, "/groups/8/about", "/groups", ["/events", "/groups/7/about"])).toBe("/groups"); // not on show
  });

  it("while a page is still loading (no back address yet): from the trail, or no arrow at all", () => {
    expect(backTarget(screens, "/groups/7/about", undefined, ["/groups", "/groups/7/about"])).toBe("/groups");
    expect(backTarget(screens, "/staff", undefined, ["/staff"])).toBe("/"); // a main screen: Home
    expect(backTarget(screens, "/", undefined, ["/"])).toBeUndefined(); // Home has none
    expect(backTarget(screens, "/", "/", ["/"])).toBeUndefined(); // nor when the top bar names Home as every screen's way back
  });
});

describe("when a screen comes back where it was left", () => {
  it("always for the back arrow and the swipe", () => {
    expect(restoresScroll("back", "/groups", [])).toBe(true);
  });

  it("for the bottom bar only for the main screen the trail started from, when deeper in it", () => {
    expect(restoresScroll("tab", "/groups", ["/groups", "/settings"])).toBe(true);
    expect(restoresScroll("tab", "/groups", ["/groups", "/settings", "/settings/name"])).toBe(true);
    expect(restoresScroll("tab", "/events", ["/groups", "/settings"])).toBe(false);
    expect(restoresScroll("tab", "/groups", ["/groups"])).toBe(false); // already there
    expect(restoresScroll("open", "/groups", ["/groups", "/settings"])).toBe(false);
  });
});

describe("how a direction is drawn", () => {
  it("slides forward and back, and does not move for a switch or no change", () => {
    expect(slideOf("forward")).toBe(GO_FORWARD);
    expect(slideOf("back")).toBe(GO_BACK);
    expect(slideOf("switch")).toBeUndefined();
    expect(slideOf(null)).toBeUndefined();
  });
});
