import { renderToStaticMarkup } from "react-dom/server";
import { createElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// web-push and Supabase talk to the network; the tests need only their shape.
const sendNotification = vi.fn();
class WebPushError extends Error {
  constructor(public statusCode: number) {
    super(`status ${statusCode}`);
  }
}
vi.mock("web-push", () => ({ default: { sendNotification, WebPushError } }));

const devices = [
  { endpoint: "https://push.example/alive", p256dh: "p1", auth: "a1" },
  { endpoint: "https://push.example/ended", p256dh: "p2", auth: "a2" },
];
const deleted: string[] = [];
const userIdsAsked: string[][] = [];
vi.mock("@supabase/supabase-js", () => ({
  createClient: () => ({
    from: () => ({
      select: () => ({
        in: (_column: string, userIds: string[]) => {
          userIdsAsked.push(userIds);
          return Promise.resolve({ data: devices, error: null });
        },
      }),
      delete: () => ({
        eq: (_column: string, endpoint: string) => {
          deleted.push(endpoint);
          return Promise.resolve({ error: null });
        },
      }),
    }),
  }),
}));

const { sendPush, serviceWorkerRoute } = await import("./server");
const { KeepPushSubscribed } = await import("./index");
const { applicationServerKey } = await import("./applicationServerKey");

const notification = { title: "Join request", body: "Linh wants to join", url: "/admin/join-requests" };

describe("sendPush", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://project.supabase.co");
    vi.stubEnv("SUPABASE_SECRET_KEY", "sb_secret_test");
    vi.stubEnv("NEXT_PUBLIC_VAPID_PUBLIC_KEY", "public");
    vi.stubEnv("VAPID_PRIVATE_KEY", "private");
    vi.stubEnv("VAPID_SUBJECT", "https://example.org");
    sendNotification.mockReset();
    deleted.length = 0;
    userIdsAsked.length = 0;
  });
  afterEach(() => vi.unstubAllEnvs());

  it("sends the notification to every device of the people given", async () => {
    sendNotification.mockResolvedValue({});

    await sendPush(["admin-1"], notification);

    expect(userIdsAsked).toEqual([["admin-1"]]);
    expect(sendNotification).toHaveBeenCalledTimes(2);
    expect(sendNotification).toHaveBeenCalledWith(
      { endpoint: "https://push.example/alive", keys: { p256dh: "p1", auth: "a1" } },
      JSON.stringify(notification),
      { vapidDetails: { subject: "https://example.org", publicKey: "public", privateKey: "private" } },
    );
  });

  it("forgets a device whose subscription ended, and still sends to the others", async () => {
    sendNotification.mockImplementation(async ({ endpoint }: { endpoint: string }) => {
      if (endpoint.endsWith("ended")) throw new WebPushError(410);
      return {};
    });

    await sendPush(["admin-1"], notification);

    expect(deleted).toEqual(["https://push.example/ended"]);
  });

  it("keeps a device that failed for another reason", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    sendNotification.mockRejectedValue(new WebPushError(500));

    await sendPush(["admin-1"], notification);

    expect(deleted).toEqual([]);
  });

  it("asks for nothing when there is no one to tell", async () => {
    await sendPush([], notification);

    expect(userIdsAsked).toEqual([]);
  });

  it("names the missing setting", async () => {
    vi.stubEnv("SUPABASE_SECRET_KEY", "");

    await expect(sendPush(["admin-1"], notification)).rejects.toThrow("SUPABASE_SECRET_KEY is not set");
  });
});

describe("serviceWorkerRoute", () => {
  it("serves a script that shows pushes and opens their page", async () => {
    const response = serviceWorkerRoute();
    const script = await response.text();

    expect(response.headers.get("Content-Type")).toBe("text/javascript; charset=utf-8");
    expect(response.headers.get("Cache-Control")).toBe("no-cache");
    expect(script).toContain('addEventListener("push"');
    expect(script).toContain('addEventListener("notificationclick"');
  });
});

describe("KeepPushSubscribed", () => {
  it("draws nothing", () => {
    expect(renderToStaticMarkup(createElement(KeepPushSubscribed))).toBe("");
  });
});

describe("applicationServerKey", () => {
  it("turns URL-safe base64 without padding into bytes", () => {
    expect(Array.from(applicationServerKey("-_8"))).toEqual([251, 255]);
  });
});
