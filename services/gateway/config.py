"""
What it does:   Holds every number and setting of the gateway, each with the reason for it, and reads the
                environment once into a `Settings` record. Secrets come from environment variables only.
Concept:        Numbers are module constants. Anything that differs per machine (keys, apps, origins, limit
                overrides) is read by `load_settings` from a mapping, so a test can pass its own mapping.
Why this design: One file to read when asking "why 8 seconds?" or "what is Groq's daily limit?".
                `load_settings` takes the environment as a parameter instead of reading `os.environ` itself,
                so tests never touch the real one.
Inputs/Outputs: A mapping of environment variables (see services/gateway/CLAUDE.md) -> `Settings`.
                A malformed value raises ValueError at startup, so a typo fails loudly, not on the first call.
Common pitfalls:
  - The Groq limits below are PLACEHOLDERS. Copy the real ones from your Groq console before relying on them.
  - A Cloudflare chat model that is not in CLOUDFLARE_NEURON_PRICES raises at startup: without its price the
    Neurons it uses cannot be counted, and the free 10,000 a day would be overspent silently.
"""

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace

# --- Who is calling (auth.py, limits.py) ---------------------------------------------------------------
# why: Supabase puts this in every user's access token (ADR 0004); anything else is not a signed-in user.
TOKEN_AUDIENCE = "authenticated"
# why: the signing algorithms Supabase's asymmetric keys use (ES256 is the default). Never HS256: that would let a
# token be "signed" with a public key as the secret (algorithm confusion).
SIGNING_ALGORITHMS = ("ES256", "RS256")
# why: Supabase rotates signing keys rarely, and an unknown `kid` already forces a refetch, so an hour is safe.
JWKS_CACHE_SECONDS = 60 * 60
# why: a token naming an unknown `kid` refetches the keys, so someone sending random kids could make us hammer
# Supabase. Once per 30 s is fast enough to pick up a rotated key and slow enough to be harmless.
JWKS_REFETCH_MIN_SECONDS = 30
# why: the keys are a tiny file on a fast server; if Supabase does not answer in 5 s it is down, and the caller
# gets 503 instead of waiting.
JWKS_FETCH_TIMEOUT_SECONDS = 5
# why: a kid works through a lesson with a few calls per second at most (a reply, a transcription, a spoken
# line). 60 a minute leaves room for that and stops a stuck loop in the client from using up the day's free quota.
USER_REQUESTS_PER_MINUTE = 60
RATE_LIMIT_WINDOW_SECONDS = 60

# --- The provider pool (providers.py) ------------------------------------------------------------------
# why: free limits are measured per minute, so a minute of rest usually clears one. (From VietCorner.)
PROVIDER_COOLDOWN_SECONDS = 60
# why: a provider that keeps failing rests 60 s, 2 min, 4 min ... 15 min at most, so a long outage costs users
# almost nothing and we still notice when it recovers. (From VietCorner.)
PROVIDER_MAX_COOLDOWN_SECONDS = 15 * 60
# why: a kid is waiting for the Companion's reply. Groq answers the first piece in under a second; past 8 s in
# total the reply is no longer a conversation, so every provider together gets 8 s to START answering.
LLM_DEADLINE_SECONDS = 8
# why: half the deadline. One hung provider then leaves the next one 4 s, instead of using all 8 (VietCorner
# chose the opposite and its 503s showed the cost: a request that hung on one provider never reached a healthy one).
LLM_PROVIDER_TIMEOUT_SECONDS = 4
# why: speech-to-text has no streaming, so the whole transcription must fit. A 10 s question takes 1-2 s on Groq.
STT_DEADLINE_SECONDS = 10
# why: the same idea as the LLM: a hung first provider must leave time for the second.
STT_PROVIDER_TIMEOUT_SECONDS = 6
# why: once a reply is streaming, a provider that goes quiet for 15 s has stalled; the stream ends with "busy"
# instead of leaving the client waiting forever.
STREAM_IDLE_TIMEOUT_SECONDS = 15
# why: Kokoro speaks one sentence at a time and its queue holds at most a few (tts-kokoro MAX_WAITING), so the
# first bytes of a 600-character text arrive within a few seconds even when it is busy.
TTS_TIMEOUT_SECONDS = 10

# --- What a request may contain (schemas.py) -----------------------------------------------------------
# why: a lesson's context plus the kid's answer is far below this; it stops one call from spending a day's tokens.
MAX_MESSAGES = 40
MAX_TOTAL_CHARS = 24_000
# why: spoken replies are short, and 1024 tokens (about 4,000 characters) is already two minutes of speech.
MAX_REPLY_TOKENS = 1024
DEFAULT_REPLY_TOKENS = 400
# why: one spoken line; also what tts-kokoro accepts.
MAX_TTS_CHARS = 600
# why: ten seconds of webm/opus is about 20 KB, so 10 MB is a few minutes of any format, and an upload is
# held in memory and sent to Groq, so it must be bounded.
MAX_AUDIO_BYTES = 10 * 1024 * 1024

# why: the formats a phone records (webm/opus on Android, mp4/m4a on iPhone) plus the common files; Groq decides by
# the file name's extension, so each type needs one.
AUDIO_FILE_EXTENSIONS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
}

# --- Quotas (quotas.py) --------------------------------------------------------------------------------
# why: switch providers at 90% of any free limit, so the switch happens before the limit is hit, and other
# traffic (a second app, a request already in flight) still fits in the last 10%.
QUOTA_SAFETY_SHARE = 0.9
# why: a provider that sends no `usage` is estimated at 4 characters a token, the usual rule of thumb for
# English; Vietnamese is nearer 2-3, so this undercounts and the provider's own `usage` is the real number.
ESTIMATED_CHARS_PER_TOKEN = 4

# --- Providers (providers.py, llm.py, stt.py) ----------------------------------------------------------
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
CLOUDFLARE_ACCOUNTS_URL = "https://api.cloudflare.com/client/v4/accounts"
# why: Workers AI's Gemma models "think" before answering by default, and no word reaches the Kid until they're done:
# with thinking on, Gemma 4 sent nothing within the 4 s share (measured 2026-12-10), and VietCorner measured 15 s for
# one sentence with Gemma (2026-11-18). Thinking off, it answers in about a second. Sent with every Workers AI chat call.
CLOUDFLARE_CHAT_EXTRA_BODY = {"chat_template_kwargs": {"enable_thinking": False}}
# why: the fastest Whisper on Groq, and the same model on Workers AI so both answers read alike (ADR 0002).
GROQ_WHISPER_MODEL = "whisper-large-v3-turbo"
CLOUDFLARE_WHISPER_MODEL = "@cf/openai/whisper-large-v3-turbo"
DEFAULT_KOKORO_URL = "http://tts-kokoro:8000"


@dataclass(frozen=True)
class DailyLimits:
    """One provider's free daily limits. None means that kind of limit does not apply to it."""

    requests: int | None = None
    tokens: int | None = None
    audio_seconds: int | None = None
    neurons: int | None = None


# The quota names are the keys. A name is one counted allowance: Groq limits each model separately, so each Groq
# chat model has its own, and Workers AI has one Neuron allowance shared by its chat model and its Whisper.
#
# PLACEHOLDER: copy from console.groq.com Settings -> Limits (free plan).
# These are the Developer-plan numbers Groq's public page showed, which are higher than the free plan's.
GROQ_CHAT_LIMITS = DailyLimits(requests=1000, tokens=200_000)
GROQ_WHISPER_LIMITS = DailyLimits(requests=2000, audio_seconds=28_800)
# Workers AI: 10,000 Neurons a day, reset at 00:00 UTC.
# Source https://developers.cloudflare.com/workers-ai/platform/pricing/ (read 2026-12-10).
CLOUDFLARE_LIMITS = DailyLimits(neurons=10_000)

DEFAULT_DAILY_LIMITS = {
    "groq": GROQ_CHAT_LIMITS,
    "groq-2": GROQ_CHAT_LIMITS,
    "groq-whisper": GROQ_WHISPER_LIMITS,
    "cloudflare": CLOUDFLARE_LIMITS,
}


@dataclass(frozen=True)
class NeuronPrice:
    """Neurons Workers AI charges per million tokens."""

    input_per_million: float
    output_per_million: float


# Source https://developers.cloudflare.com/workers-ai/platform/pricing/ (read 2026-12-10).
CLOUDFLARE_NEURON_PRICES = {
    "@cf/meta/llama-3.1-8b-instruct-fp8-fast": NeuronPrice(4119, 34868),
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast": NeuronPrice(26668, 204805),
    "@cf/google/gemma-3-12b-it": NeuronPrice(31371, 50560),
    "@cf/google/gemma-4-26b-a4b-it": NeuronPrice(9091, 27273),
    "@cf/openai/gpt-oss-20b": NeuronPrice(18182, 27273),
}
# Same source and date.
CLOUDFLARE_WHISPER_NEURONS_PER_AUDIO_MINUTE = 46.63


@dataclass(frozen=True)
class Settings:
    """Everything that comes from the environment."""

    apps: Mapping[str, str]  # app name -> its Supabase address
    allowed_origins: list[str]
    groq_api_key: str
    groq_chat_models: tuple[str, str]
    cloudflare_account_id: str
    cloudflare_api_token: str
    cloudflare_chat_model: str
    kokoro_url: str
    daily_limits: Mapping[str, DailyLimits]


def parse_apps(text: str) -> dict[str, str]:
    """`kids=https://xyz.supabase.co,demo=http://127.0.0.1:54321` -> {"kids": "https://xyz.supabase.co", ...}."""
    apps = {}
    for pair in split_list(text):
        name, separator, address = pair.partition("=")
        if not separator or not name.strip() or not address.strip():
            raise ValueError(f"APPS entry '{pair}' must look like name=https://address")
        apps[name.strip()] = address.strip().rstrip("/")
    return apps


def split_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def apply_limit_overrides(env: Mapping[str, str]) -> dict[str, DailyLimits]:
    """The default limits, with any `QUOTA_<NAME>_<KIND>` variable (e.g. QUOTA_GROQ_2_TOKENS) replacing one number."""
    limits = {}
    for name, defaults in DEFAULT_DAILY_LIMITS.items():
        overrides = {}
        for kind in (field.name for field in fields(DailyLimits)):
            variable = f"QUOTA_{name.upper().replace('-', '_')}_{kind.upper()}"
            if variable in env:
                overrides[kind] = int(env[variable])
        limits[name] = replace(defaults, **overrides)
    return limits


def load_settings(env: Mapping[str, str]) -> Settings:
    cloudflare_model = env.get("CLOUDFLARE_CHAT_MODEL", "")
    if cloudflare_model and cloudflare_model not in CLOUDFLARE_NEURON_PRICES:
        raise ValueError(
            f"CLOUDFLARE_CHAT_MODEL '{cloudflare_model}' has no Neuron price in config.CLOUDFLARE_NEURON_PRICES"
        )
    return Settings(
        apps=parse_apps(env.get("APPS", "")),
        allowed_origins=split_list(env.get("ALLOWED_ORIGINS", "")),
        groq_api_key=env.get("GROQ_API_KEY", ""),
        groq_chat_models=(env.get("GROQ_CHAT_MODEL", ""), env.get("GROQ_CHAT_MODEL_2", "")),
        cloudflare_account_id=env.get("CLOUDFLARE_ACCOUNT_ID", ""),
        cloudflare_api_token=env.get("CLOUDFLARE_API_TOKEN", ""),
        cloudflare_chat_model=cloudflare_model,
        kokoro_url=env.get("KOKORO_URL", DEFAULT_KOKORO_URL).rstrip("/"),
        daily_limits=apply_limit_overrides(env),
    )
