// The little of `speechSynthesis` that phoneVoice needs, so phoneVoice can be tested without a browser.
export type SpeechEngine = {
  // The language of each voice the phone has, such as "en-US".
  voiceLanguages(): string[];
  // Speaks `text`; `onEnd` gets null when it finished, or the reason it failed.
  say(text: string, language: string, onEnd: (error: string | null) => void): void;
};

// null when this browser has no speech at all (or there is no browser, as in a server render).
export function browserSpeechEngine(): SpeechEngine | null {
  if (typeof speechSynthesis === "undefined") return null;
  return {
    voiceLanguages: () => speechSynthesis.getVoices().map((voice) => voice.lang),
    say(text, language, onEnd) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language;
      utterance.onend = () => onEnd(null);
      utterance.onerror = (event) => onEnd(event.error);
      speechSynthesis.speak(utterance);
    },
  };
}
