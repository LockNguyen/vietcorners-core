import { isRetryable } from "./errors";

// Waits before the first retry, then before the second. Short, so a brief dropout doesn't feel like a hang.
export const BACKOFF_MS = [500, 1500];
export const RETRIES = BACKOFF_MS.length;

export type Sleep = (ms: number) => Promise<void>;

export const realSleep: Sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Runs `attempt` again after a retryable failure, up to RETRIES times. `onRetry` lets the caller count them for the log.
export async function retry<T>(attempt: () => Promise<T>, sleep: Sleep, onRetry: () => void): Promise<T> {
  for (let retries = 0; ; retries++) {
    try {
      return await attempt();
    } catch (error) {
      if (retries >= RETRIES || !isRetryable(error)) throw error;
      await sleep(BACKOFF_MS[retries]);
      onRetry();
    }
  }
}
