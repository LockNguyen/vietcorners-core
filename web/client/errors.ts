export type GatewayErrorKind = "unauthorized" | "rate-limited" | "busy" | "bad-request" | "network";

export class GatewayError extends Error {
  readonly kind: GatewayErrorKind;
  readonly status?: number;

  constructor(kind: GatewayErrorKind, options: { status?: number; cause?: unknown } = {}) {
    super(`Gateway error: ${kind}`, { cause: options.cause });
    this.name = "GatewayError";
    this.kind = kind;
    this.status = options.status;
  }
}

// What each status means to the app (services/gateway/CLAUDE.md). Every 5xx is "busy": the gateway answers 503
// when every provider is resting, and a 502 or 504 from the proxy in front of it means the same to the person.
export function errorOfStatus(status: number): GatewayError {
  if (status === 401 || status === 403) return new GatewayError("unauthorized", { status });
  if (status === 429) return new GatewayError("rate-limited", { status });
  if (status >= 500) return new GatewayError("busy", { status });
  return new GatewayError("bad-request", { status });
}

// Only a weak connection or a resting gateway is worth another try; the other kinds would fail the same way again.
export function isRetryable(error: unknown): boolean {
  return error instanceof GatewayError && (error.kind === "network" || error.kind === "busy");
}

// fetch and stream reads reject with plain errors (a dropped connection, our own timeout). The app only has to
// know about GatewayError, except when the caller itself cancelled: that is not a failure, so it passes through.
export function explain(error: unknown, callerSignal: AbortSignal | undefined): unknown {
  if (error instanceof GatewayError) return error;
  if (callerSignal?.aborted) return error;
  return new GatewayError("network", { cause: error });
}
