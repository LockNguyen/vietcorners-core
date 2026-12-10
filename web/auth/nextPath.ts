const HOME_PATH = "/";

// `next` comes from the address bar, so anyone can write anything in it. Only a path inside the app is kept:
// `//evil.com` and `/\evil.com` are read by browsers as another site, so they count as another site.
export function safeNext(next: string | null | undefined): string {
  if (!next) return HOME_PATH;
  if (!next.startsWith("/")) return HOME_PATH;
  if (next.startsWith("//") || next.startsWith("/\\")) return HOME_PATH;
  return next;
}
