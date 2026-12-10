import { GatewayError, errorOfStatus, explain } from "./errors";
import { logCall } from "./logLine";
import { type Sleep, realSleep, retry } from "./retry";
import { pieces } from "./sse";
import { type Deadline, LLM_FIRST_PIECE_MS, STT_MS, TTS_MS, startDeadline } from "./timeouts";

export type ChatMessage = { role: "system" | "user" | "assistant"; content: string };

export type GatewayClientOptions = {
  baseUrl: string;
  // Returns the signed-in user's Supabase access token. Called before every request, so a refreshed token is used.
  accessToken: () => Promise<string>;
  // The app's name, for the log line.
  app: string;
  // For tests. Defaults to the global fetch and a real timer.
  fetch?: typeof fetch;
  sleep?: Sleep;
};

export type GatewayClient = {
  llm(messages: ChatMessage[], options?: { signal?: AbortSignal }): AsyncGenerator<string>;
  transcribe(audio: Blob): Promise<string>;
  speak(text: string): Promise<Blob>;
};

type GatewayRequest<T> = {
  route: string;
  timeoutMs: number;
  signal?: AbortSignal;
  // What to send (every call is a POST).
  body: BodyInit;
  contentType?: string;
  // Reads the answer. It runs inside the deadline, and the call is retried if it throws a retryable error.
  read: (response: Response, deadline: Deadline) => Promise<T>;
};

export function createGatewayClient(options: GatewayClientOptions): GatewayClient {
  const doFetch = options.fetch ?? fetch;
  const sleep = options.sleep ?? realSleep;

  // The one place a request is made: token, deadline, retries and the log line.
  async function call<T>(request: GatewayRequest<T>): Promise<T> {
    const started = performance.now();
    let status = 0;
    let retries = 0;

    async function attempt(): Promise<T> {
      const deadline = startDeadline(request.timeoutMs, request.signal);
      try {
        const headers = new Headers({ Authorization: `Bearer ${await options.accessToken()}` });
        if (request.contentType) headers.set("Content-Type", request.contentType);
        const response = await doFetch(`${options.baseUrl}${request.route}`, {
          method: "POST",
          headers,
          body: request.body,
          signal: deadline.signal,
        });
        status = response.status;
        if (!response.ok) throw errorOfStatus(response.status);
        return await request.read(response, deadline);
      } catch (error) {
        throw explain(error, request.signal);
      } finally {
        deadline.cancel();
      }
    }

    try {
      return await retry(attempt, sleep, () => retries++);
    } finally {
      logCall({ route: request.route, status, ms: Math.round(performance.now() - started), retries, app: options.app });
    }
  }

  return {
    // The retry covers the wait for the first piece. After it, the caller has seen text, so a break is final.
    async *llm(messages, { signal } = {}) {
      const stream = await call({
        route: "/llm",
        timeoutMs: LLM_FIRST_PIECE_MS,
        signal,
        body: JSON.stringify({ messages }),
        contentType: "application/json",
        async read(response, deadline) {
          if (response.body === null) throw new GatewayError("network");
          const reply = pieces(response.body);
          const first = await reply.next();
          deadline.cancel();
          return { first, reply };
        },
      });

      try {
        if (stream.first.done) return;
        yield stream.first.value;
        yield* stream.reply;
      } catch (error) {
        throw explain(error, signal);
      }
    },

    transcribe(audio) {
      const form = new FormData();
      form.append("audio", audio);
      return call({
        route: "/stt",
        timeoutMs: STT_MS,
        body: form,
        async read(response) {
          const answer: unknown = await response.json();
          if (typeof answer === "object" && answer !== null && "text" in answer && typeof answer.text === "string") {
            return answer.text;
          }
          throw new GatewayError("network", { cause: new Error("Unexpected /stt answer") });
        },
      });
    },

    speak(text) {
      return call({
        route: "/tts",
        timeoutMs: TTS_MS,
        body: JSON.stringify({ text }),
        contentType: "application/json",
        read: (response) => response.blob(),
      });
    },
  };
}
