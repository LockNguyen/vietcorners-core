// One notification, as the service worker reads it. `url` is a path of the app, opened when the notification is tapped.
export type PushNotification = {
  title: string;
  body: string;
  url: string;
};
