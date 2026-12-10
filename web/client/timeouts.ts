// Milliseconds each kind of call may take. Generous, because the phone may be on a weak connection.
export const LLM_FIRST_PIECE_MS = 15_000;
export const STT_MS = 20_000;
export const TTS_MS = 15_000;

export type Deadline = { signal: AbortSignal; cancel(): void };

// Aborts after `ms`, or when the caller aborts, whichever comes first. A timer (not AbortSignal.timeout) so that
// `cancel()` can stop it: the LLM deadline ends at the first piece, and the rest of the reply may take longer.
export function startDeadline(ms: number, callerSignal: AbortSignal | undefined): Deadline {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(new Error(`No answer within ${ms} ms`)), ms);
  const signals = callerSignal ? [callerSignal, timeout.signal] : [timeout.signal];
  return { signal: AbortSignal.any(signals), cancel: () => clearTimeout(timer) };
}
