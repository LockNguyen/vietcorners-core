import { GatewayError } from "./errors";

type SseEvent = { text: string } | { done: true } | { error: string };

function parseEvent(data: string): SseEvent {
  const value: unknown = JSON.parse(data);
  if (typeof value === "object" && value !== null) {
    if ("text" in value && typeof value.text === "string") return { text: value.text };
    if ("done" in value && value.done === true) return { done: true };
    if ("error" in value && typeof value.error === "string") return { error: value.error };
  }
  throw new Error("Unexpected event from the gateway");
}

// The text of one event block (the lines between blank lines): its `data:` lines joined.
function dataOf(block: string): string {
  return block
    .split("\n")
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice("data:".length).trimStart())
    .join("\n");
}

// Network chunks end anywhere, even in the middle of a character, so bytes are decoded as a stream and only
// complete blocks (ending in a blank line) are parsed. What is left over waits for the next chunk.
async function* events(body: ReadableStream<Uint8Array>): AsyncGenerator<SseEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer += decoder.decode(value, { stream: true }).replaceAll("\r\n", "\n");
      let end = buffer.indexOf("\n\n");
      while (end !== -1) {
        const data = dataOf(buffer.slice(0, end));
        buffer = buffer.slice(end + 2);
        if (data !== "") yield parseEvent(data);
        end = buffer.indexOf("\n\n");
      }
    }
  } finally {
    // Stops the download when the reader gives up early (a `done` event, an error, or the caller's `break`).
    await reader.cancel();
  }
}

// The text pieces of an /llm reply. It ends at `done`; an `error` event means the providers gave out mid-reply.
export async function* pieces(body: ReadableStream<Uint8Array>): AsyncGenerator<string> {
  for await (const event of events(body)) {
    if ("text" in event) yield event.text;
    else if ("done" in event) return;
    else throw new GatewayError("busy");
  }
  throw new GatewayError("network", { cause: new Error("The reply stopped before `done`") });
}
