import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RecorderError, recorder } from "./index";
import type { MicEngine } from "./micEngine";
import { createRecorder } from "./recorder";

// A mic that records nothing: each take's audio is a Blob with the take's number in it.
function fakeMic() {
  let takes = 0;
  const cancelled: number[] = [];
  const engine: MicEngine = {
    async open() {
      takes += 1;
      const number = takes;
      return { stop: async () => new Blob([`take ${number}`], { type: "audio/webm" }), cancel: () => cancelled.push(number) };
    },
  };
  return { engine, cancelled };
}

const noLimit = { maxMs: 30_000, onLimit: () => {} };

describe("recorder", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("records one take: start, then stop gives its audio", async () => {
    const mic = createRecorder(fakeMic().engine);
    expect(mic.recording()).toBe(false);

    await mic.start(noLimit);
    expect(mic.recording()).toBe(true);
    const audio = await mic.stop();

    expect(await audio.text()).toBe("take 1");
    expect(audio.type).toBe("audio/webm");
    expect(mic.recording()).toBe(false);
  });

  it("refuses a second start while recording, and a stop when not", async () => {
    const mic = createRecorder(fakeMic().engine);
    await mic.start(noLimit);

    await expect(mic.start(noLimit)).rejects.toMatchObject({ kind: "busy" });
    await mic.stop();
    await expect(mic.stop()).rejects.toBeInstanceOf(RecorderError);
  });

  it("stops on its own at the limit and hands over the audio", async () => {
    const mic = createRecorder(fakeMic().engine);
    const onLimit = vi.fn();
    await mic.start({ maxMs: 30_000, onLimit });

    await vi.advanceTimersByTimeAsync(29_999);
    expect(onLimit).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);

    expect(onLimit).toHaveBeenCalledOnce();
    expect(await onLimit.mock.calls[0][0].text()).toBe("take 1");
    expect(mic.recording()).toBe(false);
  });

  it("a stop before the limit cancels the timer", async () => {
    const mic = createRecorder(fakeMic().engine);
    const onLimit = vi.fn();
    await mic.start({ maxMs: 1000, onLimit });
    await mic.stop();

    await vi.advanceTimersByTimeAsync(5000);
    expect(onLimit).not.toHaveBeenCalled();
  });

  it("cancel throws the take away, and does nothing when not recording", async () => {
    const fake = fakeMic();
    const mic = createRecorder(fake.engine);
    mic.cancel();
    await mic.start(noLimit);
    mic.cancel();

    expect(fake.cancelled).toEqual([1]);
    expect(mic.recording()).toBe(false);
  });

  it("says why it cannot record: no mic, or the person said no", async () => {
    await expect(createRecorder(null).start(noLimit)).rejects.toMatchObject({ kind: "unavailable" });

    const refusing: MicEngine = { open: async () => Promise.reject(Object.assign(new Error("No"), { name: "NotAllowedError" })) };
    await expect(createRecorder(refusing).start(noLimit)).rejects.toMatchObject({ kind: "denied" });

    const missing: MicEngine = { open: async () => Promise.reject(Object.assign(new Error("None"), { name: "NotFoundError" })) };
    await expect(createRecorder(missing).start(noLimit)).rejects.toMatchObject({ kind: "unavailable" });
  });

  it("is unavailable without a browser", () => {
    expect(recorder.available()).toBe(false);
  });
});
