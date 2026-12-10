import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GatewayError, createGatewayClient, phoneVoice } from "./index";
import type { ChatMessage } from "./index";
import { createPhoneVoice } from "./phoneVoice";
import type { SpeechEngine } from "./speechEngine";

const MESSAGES: ChatMessage[] = [{ role: "user", content: "Hello" }];
const encoder = new TextEncoder();

// A body that delivers the given chunks one by one, exactly as cut.
function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
}

function sse(chunks: string[]): Response {
  return new Response(streamOf(chunks), { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

const GOOD_REPLY = ['data: {"text": "Hi"}\n\n', 'data: {"text": " there"}\n\n', 'data: {"done": true, "provider": "groq"}\n\n'];

type FakeFetch = ReturnType<typeof vi.fn<typeof fetch>>;

function clientWith(fakeFetch: FakeFetch, accessToken = async () => "token-1") {
  const sleeps: number[] = [];
  const client = createGatewayClient({
    baseUrl: "http://gateway.test",
    accessToken,
    app: "demo",
    fetch: fakeFetch,
    sleep: async (ms) => {
      sleeps.push(ms);
    },
  });
  return { client, sleeps };
}

async function collect(pieces: AsyncIterable<string>): Promise<string[]> {
  const all: string[] = [];
  for await (const piece of pieces) all.push(piece);
  return all;
}

const info = vi.spyOn(console, "info").mockImplementation(() => {});

beforeEach(() => info.mockClear());
afterEach(() => vi.useRealTimers());

describe("llm", () => {
  it("yields the pieces and ends at done", async () => {
    const { client } = clientWith(vi.fn<typeof fetch>(async () => sse(GOOD_REPLY)));
    expect(await collect(client.llm(MESSAGES))).toEqual(["Hi", " there"]);
  });

  it("reads events cut mid-line and mid-JSON", async () => {
    const whole = GOOD_REPLY.join("");
    const chunks = [whole.slice(0, 9), whole.slice(9, 20), whole.slice(20, 47), whole.slice(47)];
    const { client } = clientWith(vi.fn<typeof fetch>(async () => sse(chunks)));
    expect(await collect(client.llm(MESSAGES))).toEqual(["Hi", " there"]);
  });

  it("reads a character split between two chunks", async () => {
    const bytes = encoder.encode('data: {"text": "é"}\n\ndata: {"done": true}\n\n');
    const cut = bytes.indexOf(0xc3) + 1;
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, cut));
        controller.enqueue(bytes.slice(cut));
        controller.close();
      },
    });
    const { client } = clientWith(vi.fn<typeof fetch>(async () => new Response(body)));
    expect(await collect(client.llm(MESSAGES))).toEqual(["é"]);
  });

  it("throws busy on an error event, after giving the pieces before it", async () => {
    const { client } = clientWith(
      vi.fn<typeof fetch>(async () => sse(['data: {"text": "Hi"}\n\n', 'data: {"error": "busy"}\n\n'])),
    );
    const seen: string[] = [];
    const reading = (async () => {
      for await (const piece of client.llm(MESSAGES)) seen.push(piece);
    })();
    await expect(reading).rejects.toMatchObject({ kind: "busy" });
    expect(seen).toEqual(["Hi"]);
  });

  it("sends the token and the messages", async () => {
    const fakeFetch = vi.fn<typeof fetch>(async () => sse(GOOD_REPLY));
    const { client } = clientWith(fakeFetch);
    await collect(client.llm(MESSAGES));
    const [url, init] = fakeFetch.mock.calls[0];
    expect(url).toBe("http://gateway.test/llm");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer token-1");
    expect(init?.body).toBe(JSON.stringify({ messages: MESSAGES }));
  });

  it("retries a 503 once, then succeeds, and logs one retry", async () => {
    const fakeFetch = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(new Response("", { status: 503 }))
      .mockResolvedValueOnce(sse(GOOD_REPLY));
    const { client, sleeps } = clientWith(fakeFetch);
    expect(await collect(client.llm(MESSAGES))).toEqual(["Hi", " there"]);
    expect(sleeps).toEqual([500]);
    expect(info).toHaveBeenCalledTimes(1);
    expect(info.mock.calls[0][0]).toMatchObject({ route: "/llm", status: 200, retries: 1, app: "demo" });
  });

  it("gives up after two retries with busy, waiting 0.5 s then 1.5 s", async () => {
    const fakeFetch = vi.fn<typeof fetch>(async () => new Response("", { status: 503 }));
    const { client, sleeps } = clientWith(fakeFetch);
    await expect(collect(client.llm(MESSAGES))).rejects.toMatchObject({ kind: "busy", status: 503 });
    expect(fakeFetch).toHaveBeenCalledTimes(3);
    expect(sleeps).toEqual([500, 1500]);
  });

  it("throws unauthorized at once on a 401", async () => {
    const fakeFetch = vi.fn<typeof fetch>(async () => new Response("", { status: 401 }));
    const { client } = clientWith(fakeFetch);
    await expect(collect(client.llm(MESSAGES))).rejects.toMatchObject({ kind: "unauthorized", status: 401 });
    expect(fakeFetch).toHaveBeenCalledTimes(1);
  });

  it("does not retry a 429 or a 400", async () => {
    for (const [status, kind] of [[429, "rate-limited"], [400, "bad-request"]] as const) {
      const fakeFetch = vi.fn<typeof fetch>(async () => new Response("", { status }));
      const { client } = clientWith(fakeFetch);
      await expect(collect(client.llm(MESSAGES))).rejects.toMatchObject({ kind });
      expect(fakeFetch).toHaveBeenCalledTimes(1);
    }
  });

  it("retries a network error", async () => {
    const fakeFetch = vi
      .fn<typeof fetch>()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(sse(GOOD_REPLY));
    const { client } = clientWith(fakeFetch);
    expect(await collect(client.llm(MESSAGES))).toEqual(["Hi", " there"]);
  });

  it("retries a timeout before the first piece", async () => {
    vi.useFakeTimers();
    // The first answer never comes: it only fails when the deadline aborts it.
    const hangs: typeof fetch = (_url, init) =>
      new Promise((_resolve, reject) => init?.signal?.addEventListener("abort", () => reject(init.signal?.reason)));
    const fakeFetch = vi.fn<typeof fetch>().mockImplementationOnce(hangs).mockResolvedValueOnce(sse(GOOD_REPLY));
    const { client } = clientWith(fakeFetch);
    const reading = collect(client.llm(MESSAGES));
    await vi.advanceTimersByTimeAsync(15_000);
    expect(await reading).toEqual(["Hi", " there"]);
    expect(fakeFetch).toHaveBeenCalledTimes(2);
  });

  it("does not retry a stream that broke after a piece", async () => {
    const broken = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('data: {"text": "Hi"}\n\n'));
      },
      pull(controller) {
        controller.error(new TypeError("connection lost"));
      },
    });
    const fakeFetch = vi.fn<typeof fetch>(async () => new Response(broken));
    const { client } = clientWith(fakeFetch);
    const seen: string[] = [];
    const reading = (async () => {
      for await (const piece of client.llm(MESSAGES)) seen.push(piece);
    })();
    await expect(reading).rejects.toMatchObject({ kind: "network" });
    expect(seen).toEqual(["Hi"]);
    expect(fakeFetch).toHaveBeenCalledTimes(1);
  });

  it("passes the caller's own abort through, without retrying", async () => {
    const controller = new AbortController();
    const fakeFetch = vi.fn<typeof fetch>(async (_url, init) => {
      controller.abort();
      throw init?.signal?.reason;
    });
    const { client } = clientWith(fakeFetch);
    const failure = await collect(client.llm(MESSAGES, { signal: controller.signal })).catch((error: unknown) => error);
    expect(failure).not.toBeInstanceOf(GatewayError);
    expect(fakeFetch).toHaveBeenCalledTimes(1);
  });

  it("asks for the token again on every request", async () => {
    const accessToken = vi.fn(async () => "fresh");
    const { client } = clientWith(vi.fn<typeof fetch>(async () => sse(GOOD_REPLY)), accessToken);
    await collect(client.llm(MESSAGES));
    await collect(client.llm(MESSAGES));
    expect(accessToken).toHaveBeenCalledTimes(2);
  });
});

describe("transcribe and speak", () => {
  it("sends the audio and returns the text", async () => {
    const fakeFetch = vi.fn<typeof fetch>(async () => Response.json({ text: "hello", provider: "groq" }));
    const { client } = clientWith(fakeFetch);
    expect(await client.transcribe(new Blob(["x"], { type: "audio/webm" }))).toBe("hello");
    const [url, init] = fakeFetch.mock.calls[0];
    expect(url).toBe("http://gateway.test/stt");
    expect(init?.body).toBeInstanceOf(FormData);
  });

  it("returns the WAV as a Blob", async () => {
    const fakeFetch = vi.fn<typeof fetch>(
      async () => new Response("RIFF", { headers: { "Content-Type": "audio/wav" } }),
    );
    const { client } = clientWith(fakeFetch);
    const audio = await client.speak("Hello");
    expect(await audio.text()).toBe("RIFF");
    expect(fakeFetch.mock.calls[0][1]?.body).toBe(JSON.stringify({ text: "Hello" }));
  });

  it("retries a 503 from tts", async () => {
    const fakeFetch = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(new Response("", { status: 503 }))
      .mockResolvedValueOnce(new Response("RIFF"));
    const { client } = clientWith(fakeFetch);
    await client.speak("Hello");
    expect(fakeFetch).toHaveBeenCalledTimes(2);
  });

  it("logs the route, status and timing but never the text or the token", async () => {
    const { client } = clientWith(vi.fn<typeof fetch>(async () => new Response("RIFF")));
    await client.speak("a secret sentence");
    const line = JSON.stringify(info.mock.calls[0][0]);
    expect(info.mock.calls[0][0]).toMatchObject({ route: "/tts", status: 200, retries: 0, app: "demo" });
    expect(line).not.toContain("secret");
    expect(line).not.toContain("token-1");
  });

  it("logs status 0 when nothing answered", async () => {
    const { client } = clientWith(vi.fn<typeof fetch>(async () => Promise.reject(new TypeError("offline"))));
    await expect(client.speak("Hello")).rejects.toMatchObject({ kind: "network" });
    expect(info.mock.calls[0][0]).toMatchObject({ status: 0, retries: 2 });
  });
});

describe("phoneVoice", () => {
  function fakeEngine(languages: string[], failure: string | null = null) {
    const said: { text: string; language: string }[] = [];
    const engine: SpeechEngine = {
      voiceLanguages: () => languages,
      say(text, language, onEnd) {
        said.push({ text, language });
        onEnd(failure);
      },
    };
    return { engine, said };
  }

  it("is not available without speech or without an English voice", () => {
    expect(createPhoneVoice(null).available()).toBe(false);
    expect(createPhoneVoice(fakeEngine(["fr-FR"]).engine).available()).toBe(false);
    expect(createPhoneVoice(fakeEngine(["fr-FR", "en-GB"]).engine).available()).toBe(true);
  });

  it("speaks in the phone's English voice", async () => {
    const { engine, said } = fakeEngine(["fr-FR", "en-GB"]);
    await createPhoneVoice(engine).speak("Hello");
    expect(said).toEqual([{ text: "Hello", language: "en-GB" }]);
  });

  it("rejects when there is no English voice, and when speech fails", async () => {
    await expect(createPhoneVoice(fakeEngine(["fr-FR"]).engine).speak("Hello")).rejects.toThrow("no English voice");
    await expect(createPhoneVoice(fakeEngine(["en-US"], "interrupted").engine).speak("Hello")).rejects.toThrow(
      "interrupted",
    );
  });

  it("unlocks once with an empty utterance", () => {
    const { engine, said } = fakeEngine(["en-US"]);
    const voice = createPhoneVoice(engine);
    voice.unlock();
    voice.unlock();
    expect(said).toEqual([{ text: "", language: "en-US" }]);
  });

  it("does nothing on a server, where there is no speech", () => {
    expect(() => phoneVoice.unlock()).not.toThrow();
    expect(phoneVoice.available()).toBe(false);
  });
});
