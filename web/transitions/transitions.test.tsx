import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { GO_BACK, GO_FORWARD, ScreenTransition, slide } from "./index";

describe("ScreenTransition", () => {
  it("renders its children", () => {
    const html = renderToStaticMarkup(
      <ScreenTransition>
        <p>screen</p>
      </ScreenTransition>,
    );

    expect(html).toBe("<p>screen</p>");
  });

  it("renders its children when given extra types", () => {
    const html = renderToStaticMarkup(
      <ScreenTransition extraTypes={{ "enter-world": "enter-world" }}>
        <p>screen</p>
      </ScreenTransition>,
    );

    expect(html).toBe("<p>screen</p>");
  });
});

describe("slide", () => {
  it("runs the change", () => {
    const change = vi.fn();

    slide(GO_FORWARD, change);

    expect(change).toHaveBeenCalledTimes(1);
  });
});

describe("directions", () => {
  it("are the transition types the CSS listens to", () => {
    expect(GO_FORWARD).toEqual(["go-forward"]);
    expect(GO_BACK).toEqual(["go-back"]);
  });
});
