import { type SpeechEngine, browserSpeechEngine } from "./speechEngine";

export type PhoneVoice = {
  unlock(): void;
  speak(text: string): Promise<void>;
  available(): boolean;
};

const UNLOCK_LANGUAGE = "en-US";

// Android and desktop browsers fill the voice list a moment after the page loads, so `available()` is asked
// again each time instead of once at start-up.
export function createPhoneVoice(engine: SpeechEngine | null): PhoneVoice {
  let unlocked = false;

  function englishLanguage(): string | undefined {
    return engine?.voiceLanguages().find((language) => language.toLowerCase().startsWith("en"));
  }

  return {
    // iOS only lets speech play after one speech call made inside a tap, so the app calls this from its first tap.
    unlock() {
      if (engine === null || unlocked) return;
      unlocked = true;
      engine.say("", englishLanguage() ?? UNLOCK_LANGUAGE, () => {});
    },

    available: () => englishLanguage() !== undefined,

    speak(text) {
      const language = englishLanguage();
      if (engine === null || language === undefined) {
        return Promise.reject(new Error("This phone has no English voice"));
      }
      return new Promise((resolve, reject) => {
        engine.say(text, language, (error) => {
          if (error === null) resolve();
          else reject(new Error(`The phone could not speak: ${error}`));
        });
      });
    },
  };
}

export const phoneVoice = createPhoneVoice(browserSpeechEngine());
