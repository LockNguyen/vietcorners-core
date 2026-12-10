"""
What it does:   Turns Kokoro's samples (floats from -1 to 1) into the bytes of a 16-bit mono WAV file.
Concept:        A WAV file is a small header plus the raw 16-bit samples; the standard library writes both.
Why this design: A pure function with no model, so a test can check the header and the samples exactly.
Inputs/Outputs: Input is a numpy array of floats and a sample rate. Output is the WAV file as bytes.
Common pitfalls: Floats outside -1..1 must be clipped first, or the conversion to 16 bits wraps around into loud clicks.
"""

import io
import wave

import numpy as np

# 16 bits is two bytes per sample.
BYTES_PER_SAMPLE = 2

# The largest value a signed 16-bit sample can hold.
MAX_SAMPLE = 32767


def to_wav_bytes(samples: np.ndarray, sample_rate: int) -> bytes:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * MAX_SAMPLE).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(BYTES_PER_SAMPLE)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())
    return buffer.getvalue()
