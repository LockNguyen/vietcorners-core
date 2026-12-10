export type LogLine = { route: string; status: number; ms: number; retries: number; app: string };

// One line per call. It holds numbers and names only, never the text, the audio or the token.
// `status` is 0 when no answer arrived at all.
export function logCall(line: LogLine): void {
  console.info(line);
}
