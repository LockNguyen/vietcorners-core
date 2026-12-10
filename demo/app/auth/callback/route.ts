import type { NextRequest } from "next/server";
import { handleAuthCallback } from "@vietcorners/core/auth/server";

export function GET(request: NextRequest) {
  return handleAuthCallback(request, { signInPath: "/welcome" });
}
