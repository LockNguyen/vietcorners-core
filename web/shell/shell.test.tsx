import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ScreenTransition } from "../transitions";
import { AppShell, SCREEN_ID, shellMetadata, shellViewport } from "./index";

// The real ScreenTransition, wrapped in a spy so a test can see what the shell gave it.
vi.mock("../transitions", async (importOriginal) => {
  const transitions = await importOriginal<typeof import("../transitions")>();
  return { ...transitions, ScreenTransition: vi.fn(transitions.ScreenTransition) };
});

describe("AppShell", () => {
  it("puts the children inside the canvas", () => {
    const html = renderToStaticMarkup(
      <AppShell>
        <p>hello</p>
      </AppShell>,
    );

    expect(html).toContain(`<main id="vc-screen" class="vc-shell-canvas"><p>hello</p></main>`);
  });

  it("renders the bars when given", () => {
    const html = renderToStaticMarkup(
      <AppShell top={<span>title</span>} bottom={<span>tabs</span>}>
        <p>hello</p>
      </AppShell>,
    );

    expect(html).toContain(`<header class="vc-shell-top"><span>title</span></header>`);
    expect(html).toContain(`<nav class="vc-shell-bottom"><span>tabs</span></nav>`);
  });

  it("leaves out the bars when not given", () => {
    const html = renderToStaticMarkup(
      <AppShell>
        <p>hello</p>
      </AppShell>,
    );

    expect(html).not.toContain("vc-shell-top");
    expect(html).not.toContain("vc-shell-bottom");
  });
});

describe("extraTransitions", () => {
  it("are passed to ScreenTransition as extraTypes", () => {
    const extraTransitions = { "enter-world": "enter-world" };

    renderToStaticMarkup(
      <AppShell extraTransitions={extraTransitions}>
        <p>hello</p>
      </AppShell>,
    );

    const props = vi.mocked(ScreenTransition).mock.calls.at(-1)?.[0];
    expect(props?.extraTypes).toEqual(extraTransitions);
  });
});

describe("head tags", () => {
  it("are the ones the contract lists", () => {
    expect(SCREEN_ID).toBe("vc-screen");
    expect(shellMetadata.appleWebApp).toEqual({ capable: true, statusBarStyle: "black-translucent" });
    expect(shellMetadata.other).toEqual({ "apple-mobile-web-app-capable": "yes" });
    expect(shellViewport).toEqual({ viewportFit: "cover" });
  });
});
