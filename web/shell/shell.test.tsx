import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AppShell, SCREEN_ID, shellMetadata, shellViewport } from "./index";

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

describe("head tags", () => {
  it("are the ones the contract lists", () => {
    expect(SCREEN_ID).toBe("vc-screen");
    expect(shellMetadata.appleWebApp).toEqual({ capable: true, statusBarStyle: "black-translucent" });
    expect(shellMetadata.other).toEqual({ "apple-mobile-web-app-capable": "yes" });
    expect(shellViewport).toEqual({ viewportFit: "cover" });
  });
});
