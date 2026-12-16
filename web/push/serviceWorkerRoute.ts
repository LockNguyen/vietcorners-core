import { SERVICE_WORKER } from "./serviceWorker";

// The GET handler of the app's app/sw.js/route.ts. `no-cache` so a phone picks up a new version on its next visit.
export function serviceWorkerRoute() {
  return new Response(SERVICE_WORKER, {
    headers: {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-cache",
    },
  });
}
