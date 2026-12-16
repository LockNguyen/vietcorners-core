// Each variable is written out as `process.env.…` in full: Next replaces exactly that text with the value when it builds
// the browser code. They are functions, not constants, so a missing value fails when push is used, never at build time.

// The public half of the VAPID key pair: the browser gives it to the phone's push service when it subscribes.
export function vapidPublicKey() {
  const key = process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY;
  if (!key) throw new Error("NEXT_PUBLIC_VAPID_PUBLIC_KEY is not set. Add it to .env.local.");
  return key;
}

// What the server needs to send: the private VAPID key, who to contact about the messages (an https or mailto
// address), and Supabase's secret key, to read other people's devices.
export function sendConfig() {
  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const secretKey = process.env.SUPABASE_SECRET_KEY;
  const privateKey = process.env.VAPID_PRIVATE_KEY;
  const subject = process.env.VAPID_SUBJECT;

  if (!supabaseUrl) throw new Error("NEXT_PUBLIC_SUPABASE_URL is not set. Add it to .env.local.");
  if (!secretKey) throw new Error("SUPABASE_SECRET_KEY is not set. Add it to .env.local.");
  if (!privateKey) throw new Error("VAPID_PRIVATE_KEY is not set. Add it to .env.local.");
  if (!subject) throw new Error("VAPID_SUBJECT is not set. Add it to .env.local.");

  return { supabaseUrl, secretKey, publicKey: vapidPublicKey(), privateKey, subject };
}
