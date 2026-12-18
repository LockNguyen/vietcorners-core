import { type MicEngine, type MicTake, browserMicEngine } from "./micEngine";

export type RecorderErrorKind = "unavailable" | "denied" | "busy";

export class RecorderError extends Error {
  readonly kind: RecorderErrorKind;

  constructor(kind: RecorderErrorKind, options: { cause?: unknown } = {}) {
    super(`Recorder error: ${kind}`, { cause: options.cause });
    this.name = "RecorderError";
    this.kind = kind;
  }
}

export type Recorder = {
  available(): boolean;
  recording(): boolean;
  // Starts recording. After `maxMs` it stops on its own and hands the audio to `onLimit`.
  start(options: { maxMs: number; onLimit: (audio: Blob) => void }): Promise<void>;
  // Stops and gives the audio, for the gateway's `transcribe`.
  stop(): Promise<Blob>;
  // Stops and throws the audio away (the person left the screen). Does nothing when not recording.
  cancel(): void;
};

// One take at a time: tap to talk, tap to send.
export function createRecorder(engine: MicEngine | null): Recorder {
  let take: MicTake | null = null;
  let limit: ReturnType<typeof setTimeout> | undefined;

  function finish(): MicTake {
    if (take === null) throw new RecorderError("busy", { cause: new Error("Not recording") });
    const finished = take;
    take = null;
    clearTimeout(limit);
    return finished;
  }

  return {
    available: () => engine !== null,
    recording: () => take !== null,

    async start({ maxMs, onLimit }) {
      if (engine === null) throw new RecorderError("unavailable");
      if (take !== null) throw new RecorderError("busy");
      try {
        take = await engine.open();
      } catch (error) {
        // A refused permission is a NotAllowedError; anything else means there is no mic to use.
        throw new RecorderError(error instanceof Error && error.name === "NotAllowedError" ? "denied" : "unavailable", { cause: error });
      }
      limit = setTimeout(() => void finish().stop().then(onLimit), maxMs);
    },

    async stop() {
      return finish().stop();
    },

    cancel() {
      if (take !== null) finish().cancel();
    },
  };
}

export const recorder = createRecorder(browserMicEngine());
