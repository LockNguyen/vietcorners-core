import { NextRequest } from "next/server";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { KeepSignedIn, signInErrorOf } from "./index";
import { NOT_INVITED, handleAuthCallback, refreshSession } from "./server";
import { supabaseConfig } from "./config";
import { safeNext } from "./nextPath";

const getClaims = vi.fn();
const exchangeCodeForSession = vi.fn();

vi.mock("@supabase/ssr", () => ({
  createServerClient: () => ({ auth: { getClaims } }),
}));

vi.mock("./serverSupabase", () => ({
  serverSupabase: async () => ({ auth: { exchangeCodeForSession } }),
}));

vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://localhost:54321");
vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "test-key");

afterEach(() => {
  getClaims.mockReset();
  exchangeCodeForSession.mockReset();
  vi.restoreAllMocks(); // the console spies
});

const SIGN_IN = { signInPath: "/welcome" };
const SESSION_OPTIONS = { signInPath: "/welcome", publicPaths: ["/about"] };

function request(path: string) {
  return new NextRequest(`http://localhost:3100${path}`);
}

describe("signInErrorOf", () => {
  it("is null when there is no error", () => {
    expect(signInErrorOf(new URLSearchParams(""))).toBeNull();
  });

  it("is not-invited for the refused email", () => {
    expect(signInErrorOf(new URLSearchParams("error=not-invited"))).toBe("not-invited");
  });

  it("is failed for failed and for any other error", () => {
    expect(signInErrorOf(new URLSearchParams("error=failed"))).toBe("failed");
    expect(signInErrorOf(new URLSearchParams("error=anything"))).toBe("failed");
  });
});

describe("safeNext", () => {
  it("keeps a path inside the app", () => {
    expect(safeNext("/x")).toBe("/x");
    expect(safeNext("/settings?tab=1")).toBe("/settings?tab=1");
  });

  it("sends everything else Home", () => {
    for (const next of ["//evil.com", "/\\evil.com", "https://evil.com", "x", "", null, undefined]) {
      expect(safeNext(next)).toBe("/");
    }
  });
});

describe("supabaseConfig", () => {
  it("returns the two values", () => {
    expect(supabaseConfig()).toEqual({ url: "http://localhost:54321", publishableKey: "test-key" });
  });

  it("names the missing variable", () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "");
    expect(() => supabaseConfig()).toThrow("NEXT_PUBLIC_SUPABASE_URL");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "http://localhost:54321");

    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "");
    expect(() => supabaseConfig()).toThrow("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY");
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "test-key");
  });
});

describe("handleAuthCallback", () => {
  it("goes Home after swapping the code for a session", async () => {
    exchangeCodeForSession.mockResolvedValue({ error: null });

    const response = await handleAuthCallback(request("/auth/callback?code=abc"), SIGN_IN);

    expect(exchangeCodeForSession).toHaveBeenCalledWith("abc");
    expect(response.headers.get("location")).toBe("http://localhost:3100/");
  });

  it("goes to `next` when it is a path of the app, and Home when it is not", async () => {
    exchangeCodeForSession.mockResolvedValue({ error: null });

    const inside = await handleAuthCallback(request("/auth/callback?code=abc&next=/settings"), SIGN_IN);
    const outside = await handleAuthCallback(request("/auth/callback?code=abc&next=//evil.com"), SIGN_IN);

    expect(inside.headers.get("location")).toBe("http://localhost:3100/settings");
    expect(outside.headers.get("location")).toBe("http://localhost:3100/");
  });

  it("goes back to sign-in with not-invited when the hook refused the email", async () => {
    const response = await handleAuthCallback(
      request(`/auth/callback?error=server_error&error_description=Error+${NOT_INVITED}`),
      SIGN_IN,
    );

    expect(response.headers.get("location")).toBe("http://localhost:3100/welcome?error=not-invited");
  });

  it("goes back to sign-in with failed for another error", async () => {
    const response = await handleAuthCallback(
      request("/auth/callback?error=access_denied&error_description=Access+denied"),
      SIGN_IN,
    );

    expect(response.headers.get("location")).toBe("http://localhost:3100/welcome?error=failed");
  });

  it("goes back to sign-in with failed when there is no code", async () => {
    const response = await handleAuthCallback(request("/auth/callback"), SIGN_IN);

    expect(response.headers.get("location")).toBe("http://localhost:3100/welcome?error=failed");
  });

  it("goes back to sign-in with failed when the code cannot be swapped, and logs why", async () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    exchangeCodeForSession.mockResolvedValue({ error: new Error("bad code") });

    const response = await handleAuthCallback(request("/auth/callback?code=abc"), SIGN_IN);

    expect(response.headers.get("location")).toBe("http://localhost:3100/welcome?error=failed");
    expect(log).toHaveBeenCalledWith("Sign-in failed: Error: bad code");
  });

  it("logs nothing for a refused email: that is the allowlist working", async () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});

    await handleAuthCallback(request(`/auth/callback?error=server_error&error_description=Error+${NOT_INVITED}`), SIGN_IN);

    expect(log).not.toHaveBeenCalled();
  });
});

describe("refreshSession", () => {
  const signedOut = { data: null };
  const signedIn = { data: { claims: { sub: "user-1" } } };

  it("sends a signed-out visitor on a private page to sign-in", async () => {
    getClaims.mockResolvedValue(signedOut);

    const response = await refreshSession(request("/settings?x=1"), SESSION_OPTIONS);

    expect(response.headers.get("location")).toBe("http://localhost:3100/welcome");
  });

  it("sends a signed-in visitor on the sign-in page Home", async () => {
    getClaims.mockResolvedValue(signedIn);

    const response = await refreshSession(request("/welcome"), SESSION_OPTIONS);

    expect(response.headers.get("location")).toBe("http://localhost:3100/");
  });

  it("lets a signed-in visitor through on a private page", async () => {
    getClaims.mockResolvedValue(signedIn);

    const response = await refreshSession(request("/settings"), SESSION_OPTIONS);

    expect(response.headers.get("location")).toBeNull();
  });

  it("never redirects the sign-in page, the callback, an API route or a public path when signed out", async () => {
    getClaims.mockResolvedValue(signedOut);

    for (const path of ["/welcome", "/auth/callback", "/api/x", "/about"]) {
      const response = await refreshSession(request(path), SESSION_OPTIONS);
      expect(response.headers.get("location")).toBeNull();
    }
  });
});

describe("KeepSignedIn", () => {
  it("draws nothing", () => {
    expect(renderToStaticMarkup(<KeepSignedIn />)).toBe("");
  });
});
