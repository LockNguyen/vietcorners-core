// The service worker, served at /sw.js by the app's one-line route (serviceWorkerRoute). It lives here as text so every
// app gets the same one without copying a file into public/. It only shows notifications: no caching.
export const SERVICE_WORKER = `
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// Every push must show a notification, or Safari ends the subscription.
self.addEventListener("push", (event) => {
  const notification = event.data ? event.data.json() : { title: "", body: "", url: "/" };
  event.waitUntil(
    self.registration.showNotification(notification.title, {
      body: notification.body,
      icon: "/icon",
      data: { url: notification.url },
    }),
  );
});

// Opens the notification's page: in the app's window when one is open, otherwise in a new one. A window this worker
// does not control yet cannot be navigated, so that case opens a new one too.
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(event.notification.data.url, self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((windows) => {
      const open = windows[0];
      if (!open) return self.clients.openWindow(url);
      return open
        .focus()
        .then(() => open.navigate(url))
        .catch(() => self.clients.openWindow(url));
    }),
  );
});
`;
