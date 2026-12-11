"""
What it does:   Holds the list of providers and asks them in order of preference, skipping any provider that is
                resting (temporary trouble), disabled (permanent trouble) or near its free daily limit, all within
                one time budget. VietCorner's `rag/providers.py`, rebuilt async.
Concept:        Primary + fallbacks. Every free tier caps what it gives, so the first (fastest) provider
                eventually throttles; while it rests, the next one answers. Several small free tiers then behave
                like one larger one, and the fastest one answers whenever it can.
Why this design: The pool takes the actual network call as a parameter (`attempt`), so the rotation, the cooldown
                and the failover are tested with fakes, without a key or a network. The pool knows nothing about
                Groq or Cloudflare: it only knows Provider records and two exceptions of its own.
                `attempt` must translate network errors into ProviderBusy (rest it) or ProviderBroken (drop it);
                anything else is a bug in our code and is allowed to crash, not hidden as a provider problem.
                `send_to_provider` does that translation once for every caller.
                The deadline covers the whole request, so trying four slow providers can't add up to 4 x 4 s, and
                each provider gets at most a fixed share of it, so one stuck provider can't use it all.
                A provider that keeps failing rests longer each time (60 s, 2 min, 4 min ... 15 min): a degraded
                provider stops costing users seconds every minute, and one success forgives it.
                A provider at its quota share (quotas.py) is skipped like a resting one, without being asked.
                Everything is `async`: `asyncio.timeout` cancels an attempt that outlives its share.
Inputs/Outputs: Settings -> `chat_providers` / `stt_providers` lists. `ProviderPool.ask(attempt)` -> (what the
                attempt returned, the Provider that answered), or AllProvidersFailed (503) naming every reason in
                its `reasons` (for the log; the client only sees "try again").
Common pitfalls:
  - Treating every error as permanent. One timeout would then remove a provider until the service restarts.
  - Treating every error as temporary. A wrong model id would then be retried every minute forever.
  - Putting a slow provider first. Order is preference: fastest first for anything waited on.
  - Forgetting that each provider has its own model id. "The model" and "the provider" travel together.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import TypeVar

import httpx

from config import (
    CLOUDFLARE_ACCOUNTS_URL,
    CLOUDFLARE_CHAT_EXTRA_BODY,
    CLOUDFLARE_NEURON_PRICES,
    CLOUDFLARE_WHISPER_MODEL,
    GROQ_BASE_URL,
    GROQ_WHISPER_MODEL,
    PROVIDER_COOLDOWN_SECONDS,
    PROVIDER_MAX_COOLDOWN_SECONDS,
    NeuronPrice,
    Settings,
)
from errors import Unavailable

Reply = TypeVar("Reply")  # whatever one attempt returns: a started chat stream, or a transcription


class ProviderBusy(Exception):
    """Temporary trouble (rate limit, timeout, network, 5xx). Rest the provider, then try it again."""


class ProviderBroken(Exception):
    """Permanent trouble (rejected key, unknown model). Stop asking this provider until the service restarts."""


class AllProvidersFailed(Unavailable):
    """Every provider is resting, broken, out of quota or out of time. Temporary, so the API answers 503."""

    def __init__(self, reasons: list[str]):
        super().__init__("Every provider is busy, try again.")
        self.reasons = reasons


@dataclass(frozen=True)
class Provider:
    """One way to get an answer: an address, a key, and the model to ask."""

    name: str  # "groq", "groq-2", "cloudflare": what the client is told and the pool's label
    quota: str  # which daily allowance it draws on (config.DEFAULT_DAILY_LIMITS)
    base_url: str
    api_key: str
    model: str
    neuron_price: NeuronPrice | None = None  # only Workers AI chat; Groq is counted in tokens
    # Provider-specific fields sent with every chat call (config.CLOUDFLARE_CHAT_EXTRA_BODY).
    extra_body: Mapping[str, object] = field(default_factory=dict)


def chat_providers(settings: Settings) -> list[Provider]:
    """Chat providers in order of preference: Groq's two models, then Workers AI. One without a key or a model
    id is skipped silently, so turning one on means pasting it into .env, not editing code."""
    providers = []
    for number, model in enumerate(settings.groq_chat_models, start=1):
        if settings.groq_api_key and model:
            name = "groq" if number == 1 else f"groq-{number}"
            providers.append(Provider(name, name, GROQ_BASE_URL, settings.groq_api_key, model))
    if settings.cloudflare_account_id and settings.cloudflare_api_token and settings.cloudflare_chat_model:
        providers.append(
            Provider(
                "cloudflare",
                "cloudflare",
                f"{CLOUDFLARE_ACCOUNTS_URL}/{settings.cloudflare_account_id}/ai/v1",
                settings.cloudflare_api_token,
                settings.cloudflare_chat_model,
                CLOUDFLARE_NEURON_PRICES[settings.cloudflare_chat_model],
                CLOUDFLARE_CHAT_EXTRA_BODY,
            )
        )
    return providers


def stt_providers(settings: Settings) -> list[Provider]:
    """Speech-to-text in order of preference (ADR 0002): Groq Whisper, then Workers AI Whisper."""
    providers = []
    if settings.groq_api_key:
        providers.append(Provider("groq", "groq-whisper", GROQ_BASE_URL, settings.groq_api_key, GROQ_WHISPER_MODEL))
    if settings.cloudflare_account_id and settings.cloudflare_api_token:
        providers.append(
            Provider(
                "cloudflare",
                "cloudflare",
                f"{CLOUDFLARE_ACCOUNTS_URL}/{settings.cloudflare_account_id}/ai/run",
                settings.cloudflare_api_token,
                CLOUDFLARE_WHISPER_MODEL,
            )
        )
    return providers


async def send_to_provider(client: httpx.AsyncClient, request: httpx.Request, stream: bool) -> httpx.Response:
    """Send a request and sort any failure into busy or broken, the same way for every provider.

    429, 5xx and network trouble are busy. Any other refusal (400, 401, 403, 404) means our key, our model id or
    our request is wrong, and asking again will not help, so it is broken.
    """
    try:
        response = await client.send(request, stream=stream)
    except httpx.HTTPError as error:
        raise ProviderBusy(f"network: {type(error).__name__}") from error
    if response.is_success:
        return response
    if stream:
        await response.aclose()
    if response.status_code == 429 or response.status_code >= 500:
        raise ProviderBusy(f"HTTP {response.status_code}")
    raise ProviderBroken(f"HTTP {response.status_code}")


@dataclass
class ProviderPool:
    """Asks providers in order of preference, resting busy ones and dropping broken ones, within one time budget."""

    providers: list[Provider]
    # Whether a provider's quota still has room (quotas.Quotas.has_room, by the provider's quota name).
    has_room: Callable[[str], bool]
    deadline_seconds: float  # for the whole request, every provider included
    provider_timeout_seconds: float  # the most one provider may use of it
    cooldown_seconds: float = PROVIDER_COOLDOWN_SECONDS  # the first rest; it doubles on each failure in a row
    max_cooldown_seconds: float = PROVIDER_MAX_COOLDOWN_SECONDS
    # Injected so tests can move time without sleeping.
    now: Callable[[], float] = time.monotonic
    _resting_until: dict[str, float] = field(default_factory=dict)
    _failures_in_a_row: dict[str, int] = field(default_factory=dict)
    _disabled: set[str] = field(default_factory=set)

    async def ask(self, attempt: Callable[[Provider], Awaitable[Reply]]) -> tuple[Reply, Provider]:
        """Run `attempt(provider)` on providers in list order until one succeeds, each within its share of the time.

        `attempt` raises ProviderBusy or ProviderBroken. Raises AllProvidersFailed (temporary: the API answers 503)
        listing every provider's reason.
        """
        if not self.providers:
            # Keys are optional (a provider without one is skipped), so say so plainly in the log.
            raise AllProvidersFailed(["no provider has a key: set them in .env"])

        reasons: list[str] = []
        deadline = self.now() + self.deadline_seconds

        for provider in self.providers:
            if provider.name in self._disabled:
                reasons.append(f"{provider.name}: broken until restart")
                continue
            if self._resting_until.get(provider.name, 0.0) > self.now():
                reasons.append(f"{provider.name}: resting")
                continue
            if not self.has_room(provider.quota):
                reasons.append(f"{provider.name}: near its daily limit")
                continue

            seconds_left = deadline - self.now()
            if seconds_left <= 0:
                reasons.append("out of time")
                break

            try:
                async with asyncio.timeout(min(seconds_left, self.provider_timeout_seconds)):
                    reply = await attempt(provider)
            except (ProviderBusy, TimeoutError) as error:
                # Rest this provider, then try the next one immediately: that is the whole point of the pool.
                self.mark_busy(provider)
                reasons.append(f"{provider.name}: {str(error) or 'timed out'}"[:120])  # a timeout has no message
                continue
            except ProviderBroken as error:
                # A rejected key or an unknown model will not fix itself, so stop asking this one.
                self._disabled.add(provider.name)
                reasons.append(f"{provider.name}: {error}"[:120])
                continue

            self._failures_in_a_row[provider.name] = 0  # one success forgives earlier failures
            return reply, provider

        raise AllProvidersFailed(reasons)

    def mark_busy(self, provider: Provider) -> None:
        """Rest a provider that just failed: doubles with each failure in a row, up to a maximum.
        Also called when a stream breaks after it started, which `ask` can no longer see."""
        failures = self._failures_in_a_row.get(provider.name, 0) + 1
        self._failures_in_a_row[provider.name] = failures
        rest = min(self.cooldown_seconds * 2 ** (failures - 1), self.max_cooldown_seconds)
        self._resting_until[provider.name] = self.now() + rest
