import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { NavigationProvider, useBackStep } from "./index";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ replace: vi.fn() }),
}));

const screens = { main: ["/"], detours: ["/settings"] };

function BackArrow() {
  return <p>{useBackStep() === undefined ? "no way back" : "has a way back"}</p>;
}

describe("NavigationProvider", () => {
  it("renders its children", () => {
    const html = renderToStaticMarkup(
      <NavigationProvider screens={screens}>
        <p>screen</p>
      </NavigationProvider>,
    );

    expect(html).toBe("<p>screen</p>");
  });
});

describe("useBackStep", () => {
  it("returns undefined on a main screen with an empty trail", () => {
    const html = renderToStaticMarkup(
      <NavigationProvider screens={screens}>
        <BackArrow />
      </NavigationProvider>,
    );

    expect(html).toBe("<p>no way back</p>");
  });
});
