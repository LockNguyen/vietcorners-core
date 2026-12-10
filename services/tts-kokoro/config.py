"""
What it does:   Holds every number and setting of the tts-kokoro service, each with the reason for its value.
Concept:        One file of constants, so nothing is a magic number elsewhere. Only the two knobs that
                differ per machine are read from environment variables.
Why this design: A reader (or the owner tuning the VM) changes one line here and nothing else.
Inputs/Outputs: Input is the environment (ONNX_THREADS, MAX_WAITING). Output is the constants below.
Common pitfalls: ONNX_THREADS above the container's CPU cap makes the threads fight each other and run slower.
"""

import os

# Where the Dockerfile puts the model files. Nothing is downloaded at run time.
MODEL_PATH = "/models/kokoro-v1.0.int8.onnx"
VOICES_PATH = "/models/voices-v1.0.bin"

# Compose caps the container at 1 CPU, so one intra-op thread is all it can use. Raise both together.
# Measured on a developer PC in Docker (--cpus 1.0, 1 thread): 3.0-3.2 s to speak a 16-word sentence (5 s of audio).
# Not yet measured on the VM; replace this line with that number.
ONNX_THREADS = int(os.environ.get("ONNX_THREADS", "1"))

# Only one sentence is spoken at a time, so ONNX needs no parallelism between operators.
ONNX_INTER_OP_THREADS = 1

# Requests allowed to wait behind the one being spoken. Each takes about a second, so a longer queue
# only makes the caller wait for speech it no longer needs. Over it, the caller gets 503 and retries.
MAX_WAITING = int(os.environ.get("MAX_WAITING", "4"))

# Kokoro's native output rate. The browser plays WAV at any rate, so we never resample.
SAMPLE_RATE = 24000

# The longest text accepted: about two spoken sentences, which is all the Companion says at once.
MAX_TEXT_CHARS = 600

# Normal speaking pace; the kid's reading level does not need slower or faster speech.
SPEED = 1.0

# The language Kokoro's English voices (af_, am_, bf_, bm_) are phonemized with.
LANGUAGE = "en-us"

# One voice everywhere. For now af_heart; the owner picks the final voice by listening to the list below.
DEFAULT_VOICE = "af_heart"

# English voices of voices-v1.0.bin that a caller may try instead of the default.
ALLOWED_VOICES = ("af_heart", "af_bella", "am_michael", "am_fenrir", "bf_emma", "bm_george")
