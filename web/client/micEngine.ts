// The little of getUserMedia and MediaRecorder that the recorder needs, so the recorder can be tested without a
// browser.
export type MicTake = {
  // Stops recording and gives the audio.
  stop(): Promise<Blob>;
  // Stops recording and throws the audio away.
  cancel(): void;
};

export type MicEngine = {
  // Asks for the mic (the browser asks the person the first time) and starts recording.
  open(): Promise<MicTake>;
};

// Types the gateway's speech-to-text accepts, in order of preference: iPhones record mp4, other browsers webm.
const TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"];

// null when this browser cannot record (or there is no browser, as in a server render).
export function browserMicEngine(): MicEngine | null {
  if (typeof MediaRecorder === "undefined" || typeof navigator === "undefined" || !navigator.mediaDevices) return null;
  const mimeType = TYPES.find((type) => MediaRecorder.isTypeSupported(type));

  return {
    async open() {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const media = new MediaRecorder(stream, mimeType === undefined ? undefined : { mimeType });
      const chunks: Blob[] = [];
      media.ondataavailable = (event) => chunks.push(event.data);
      // Releasing the tracks turns off the phone's "mic in use" light.
      const release = () => stream.getTracks().forEach((track) => track.stop());
      media.start();

      return {
        stop() {
          return new Promise((resolve) => {
            media.onstop = () => {
              release();
              resolve(new Blob(chunks, { type: media.mimeType }));
            };
            media.stop();
          });
        },
        cancel() {
          media.onstop = release;
          media.stop();
        },
      };
    },
  };
}
