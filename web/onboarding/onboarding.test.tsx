import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { InstallGate, NotificationsBanner, NotificationsGate } from "./index";
import { InstallGuide } from "./InstallGuide";

// The guide is drawn after the browser has been asked, so the server only ever draws it for the browser to
// show. A test gives it a page address, as the browser would.
vi.stubGlobal("window", { location: { href: "https://app.example.com/welcome" } });

describe("InstallGate", () => {
  it("renders nothing on the server, which cannot know how the page was opened", () => {
    expect(renderToStaticMarkup(<InstallGate appName="Demo"><p>sign in</p></InstallGate>)).toBe("");
  });
});

describe("NotificationsGate", () => {
  it("renders its children on the server", () => {
    expect(renderToStaticMarkup(<NotificationsGate><p>app</p></NotificationsGate>)).toBe("<p>app</p>");
  });
});

describe("NotificationsBanner", () => {
  it("renders nothing on the server", () => {
    expect(renderToStaticMarkup(<NotificationsBanner />)).toBe("");
  });
});

function guide(device: "iphone" | "inApp" | "android" | "computer", options: { onIphone?: boolean; canInstall?: boolean } = {}) {
  return renderToStaticMarkup(
    <InstallGuide
      appName="Demo"
      device={device}
      onIphone={options.onIphone ?? false}
      canInstall={options.canInstall ?? false}
      installed={false}
      onInstall={vi.fn()}
      onContinueInBrowser={vi.fn()}
    />,
  );
}

describe("InstallGuide", () => {
  it("shows the Share steps on an iPhone, with no button", () => {
    const html = guide("iphone");

    expect(html).toContain("<h1>Install Demo</h1>");
    expect(html).toContain("Add to Home Screen");
    expect(html).not.toContain("<button");
  });

  it("offers Install on Android only when Chrome has offered its prompt", () => {
    expect(guide("android", { canInstall: true })).toContain(">Install</button>");
    expect(guide("android")).not.toContain("<button");
  });

  it("offers Continue in this browser on a computer", () => {
    expect(guide("computer")).toContain("Continue in this browser");
  });

  it("offers Open in Safari and Copy the address inside an iPhone's in-app browser", () => {
    const html = guide("inApp", { onIphone: true });

    expect(html).toContain(`href="x-safari-https://app.example.com/welcome"`);
    expect(html).toContain("Copy the address");
  });

  it("offers only Copy the address inside Android's in-app browser", () => {
    const html = guide("inApp");

    expect(html).not.toContain("x-safari-");
    expect(html).toContain("Copy the address");
  });
});
