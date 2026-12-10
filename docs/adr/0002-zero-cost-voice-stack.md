---
status: accepted
---

# A $0 voice stack: hosted free tiers plus pre-recorded Kokoro

The budget is $0 beyond the LLM free tiers, so hosted voice platforms like Vapi (charged per minute) are out. Speech-to-text uses **Groq Whisper** (fastest), then **Workers AI Whisper** while Groq is resting. Both are free tiers, so no CPU-heavy speech-to-text runs on our VM. Live word-by-word recognition (Read Aloud) uses the browser's built-in recognition, which works in Home Screen apps on the devices we tested. Text-to-speech is **Kokoro-82M** on our VM, the only model we host. Fixed lines (each Step's question, fillers, praise) are **pre-recorded once, when content is uploaded**, so they play instantly. Live replies (hints, explanations) are spoken sentence by sentence while the LLM is still writing. One voice is used everywhere.

## Considered Options

- **Vapi (Deepgram + LLM + ElevenLabs).** Rejected: about 1 s replies, but per-minute fees.
- **Moonshine speech-to-text on the VM.** Dropped: the browser covers live recognition, and the free tiers cover the rest.
- **Workers AI Deepgram Aura for speech.** Rejected: its free allowance covers only about 3,700 characters a day.
- **Fall back to the phone's voice when Kokoro is busy.** Postponed: two different voices sound odd. It comes back if replies prove slow.

## Consequences

- **Kokoro is the only CPU-heavy work in the core.** Upload-time pre-recording runs as a low-priority batch, so live replies always go first.
- Expected time from the kid going quiet to the Companion speaking: about 1–1.5 s for LLM replies, close to instant for fixed lines. Estimated, not yet measured on the VM.
