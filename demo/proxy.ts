import type { NextRequest } from "next/server";
import { refreshSession } from "@vietcorners/core/auth/server";

export function proxy(request: NextRequest) {
  return refreshSession(request, { signInPath: "/welcome", publicPaths: [] });
}

export const config = {
  // Static files are skipped: iOS fetches the icon, the manifest and the launch pictures before anyone signs in,
  // and a redirect to the sign-in page would leave the Home Screen icon or the launch screen blank.
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sw.js|manifest.webmanifest|robots.txt|sitemap.xml|apple-touch-icon|icons/|images/|launch/).*)",
  ],
};
