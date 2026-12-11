"""
What it does:   Asks the provider pool for a streamed chat reply: opens the first provider that can start, reads
                its first piece of text, and hands back the rest as an async iterator, counting the quota as it ends.
Concept:        Streaming starts once. The pool's attempt is "open the stream AND read the first piece", so a
                provider that is busy or answers nothing is skipped before the caller has sent its 200. After that,
                a failure can only end the stream (`StreamInterrupted`).
Why this design: Groq and Workers AI both speak the OpenAI chat format, so one attempt serves both. Tokens are
                counted from the provider's own `usage` (asked for with `stream_options.include_usage`), or
                estimated from characters when a provider sends none. Workers AI is metered in Neurons, which
                are computed from those tokens and the model's price.
Inputs/Outputs: `open_chat(pool, client, quotas, app, request)` -> `OpenedChat(provider_name, pieces)`, or
                AllProvidersFailed. `pieces` yields text, and raises StreamInterrupted if the provider fails
                mid-way.
Common pitfalls:
  - Closing the response before the stream is read. It stays open inside `ChatReply` until `pieces` finishes.
  - Not closing it when the client disconnects: `pieces` closes in `finally`, which runs when the generator is closed.
  - Counting only finished streams. A stream cut off by the client still cost the provider tokens.
"""

import math
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ValidationError

from config import ESTIMATED_CHARS_PER_TOKEN, STREAM_IDLE_TIMEOUT_SECONDS
from providers import Provider, ProviderBusy, ProviderPool, send_to_provider
from quotas import Quotas, Usage
from schemas import LlmRequest

SSE_DATA_PREFIX = "data:"
SSE_DONE = "[DONE]"


class StreamInterrupted(Exception):
    """The provider's stream broke or sent something unreadable."""


class Delta(BaseModel):
    content: str | None = None


class Choice(BaseModel):
    delta: Delta


class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class ChatChunk(BaseModel):
    """One `data:` line of an OpenAI-format stream. The last one holds `usage` and no choices."""

    choices: list[Choice] = []
    usage: TokenUsage | None = None


async def read_chunks(response: httpx.Response) -> AsyncIterator[ChatChunk]:
    try:
        async for line in response.aiter_lines():
            if not line.startswith(SSE_DATA_PREFIX):
                continue  # blank separators and keep-alive comments
            data = line.removeprefix(SSE_DATA_PREFIX).strip()
            if data == SSE_DONE:
                return
            yield ChatChunk.model_validate_json(data)
    except (httpx.HTTPError, ValidationError) as error:
        raise StreamInterrupted(type(error).__name__) from error


def estimate_tokens(characters: int) -> int:
    return math.ceil(characters / ESTIMATED_CHARS_PER_TOKEN)


class ChatReply:
    """A provider's open stream. The first piece is already read; `pieces` yields it, then the rest."""

    def __init__(self, provider: Provider, response: httpx.Response, prompt_chars: int):
        self.provider = provider
        self._response = response
        self._prompt_chars = prompt_chars
        self._chunks = read_chunks(response)
        self._first_piece = ""
        self._completion_chars = 0
        self._token_usage: TokenUsage | None = None

    async def read_first_piece(self) -> None:
        try:
            async for chunk in self._chunks:
                self._token_usage = chunk.usage or self._token_usage
                if text_of(chunk):
                    self._first_piece = text_of(chunk)
                    self._completion_chars = len(self._first_piece)
                    return
        except StreamInterrupted as error:
            raise ProviderBusy(f"unreadable reply: {error}") from error
        raise ProviderBusy("empty reply")

    async def pieces(self) -> AsyncIterator[str]:
        try:
            yield self._first_piece
            async for chunk in self._chunks:
                self._token_usage = chunk.usage or self._token_usage
                if text_of(chunk):
                    self._completion_chars += len(text_of(chunk))
                    yield text_of(chunk)
        finally:
            await self._response.aclose()

    def usage(self) -> Usage:
        """What this call cost. The provider's numbers when it sent them, else an estimate from characters."""
        if self._token_usage:
            prompt_tokens = self._token_usage.prompt_tokens
            completion_tokens = self._token_usage.completion_tokens
        else:
            prompt_tokens = estimate_tokens(self._prompt_chars)
            completion_tokens = estimate_tokens(self._completion_chars)
        price = self.provider.neuron_price
        neurons = 0.0
        if price:
            neurons = (
                prompt_tokens * price.input_per_million + completion_tokens * price.output_per_million
            ) / 1_000_000
        return Usage(requests=1, tokens=prompt_tokens + completion_tokens, neurons=neurons)


def text_of(chunk: ChatChunk) -> str:
    return chunk.choices[0].delta.content or "" if chunk.choices else ""


@dataclass
class OpenedChat:
    provider_name: str
    pieces: AsyncIterator[str]


async def open_chat(
    pool: ProviderPool, client: httpx.AsyncClient, quotas: Quotas, app: str, request: LlmRequest
) -> OpenedChat:
    prompt_chars = sum(len(message.content) for message in request.messages)

    async def attempt(provider: Provider) -> ChatReply:
        return await start_reply(client, provider, request, prompt_chars)

    reply, provider = await pool.ask(attempt)
    return OpenedChat(provider.name, metered_pieces(pool, quotas, app, reply))


async def start_reply(
    client: httpx.AsyncClient, provider: Provider, request: LlmRequest, prompt_chars: int
) -> ChatReply:
    http_request = client.build_request(
        "POST",
        f"{provider.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {provider.api_key}"},
        json={
            "model": provider.model,
            "messages": [message.model_dump() for message in request.messages],
            "max_tokens": request.max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            **provider.extra_body,
        },
        timeout=STREAM_IDLE_TIMEOUT_SECONDS,
    )
    response = await send_to_provider(client, http_request, stream=True)
    started = False
    try:
        reply = ChatReply(provider, response, prompt_chars)
        await reply.read_first_piece()
        started = True
        return reply
    finally:
        if not started:
            await response.aclose()


async def metered_pieces(pool: ProviderPool, quotas: Quotas, app: str, reply: ChatReply) -> AsyncIterator[str]:
    try:
        async with aclosing(reply.pieces()) as pieces:  # closes the provider's response even if the client leaves
            async for piece in pieces:
                yield piece
    except StreamInterrupted:
        pool.mark_busy(reply.provider)  # `ask` can no longer see this failure, so tell the pool
        raise
    finally:
        quotas.record(app, reply.provider.quota, reply.usage())
