"""
What it does:   Test helpers shared by the test files: settings, a signing key with its JWKS, and a fake world
                (Supabase, Groq, Workers AI, Kokoro) behind one `httpx.MockTransport`.
Concept:        The real code talks to the network only through one `httpx.AsyncClient`, so a transport that
                answers from memory replaces every outside service at once.
Why this design: No network and no real key in any test. `FakeWorld` records every request it got, so a test can
                check what was sent (and that nothing secret leaked).
Inputs/Outputs: Used by tests/test_*.py.
Common pitfalls: The fake answers are the shapes the providers document; they prove our code handles those shapes,
                not that the provider still sends them.
"""

import json
import time
from dataclasses import dataclass, field

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from config import DEFAULT_DAILY_LIMITS, Settings

APP_ADDRESS = "https://kids.supabase.test"
ISSUER = f"{APP_ADDRESS}/auth/v1"
GROQ_HOST = "api.groq.com"
CLOUDFLARE_HOST = "api.cloudflare.com"
KOKORO_HOST = "kokoro.test"
GROQ_KEY = "groq-test-key"
CLOUDFLARE_TOKEN = "cloudflare-test-token"


def make_settings(**changes: object) -> Settings:
    values = dict(
        apps={"kids": APP_ADDRESS},
        allowed_origins=["https://kids.example.test"],
        groq_api_key=GROQ_KEY,
        groq_chat_models=("groq-model-1", "groq-model-2"),
        cloudflare_account_id="acct",
        cloudflare_api_token=CLOUDFLARE_TOKEN,
        cloudflare_chat_model="@cf/meta/llama-3.1-8b-instruct-fp8-fast",
        kokoro_url=f"http://{KOKORO_HOST}",
        daily_limits=DEFAULT_DAILY_LIMITS,
    )
    values.update(changes)
    return Settings(**values)


class SigningKey:
    """A throwaway ES256 key pair, like the ones a Supabase project signs with."""

    def __init__(self, key_id: str = "key-1"):
        self.key_id = key_id
        self._private_key = ec.generate_private_key(ec.SECP256R1())

    def jwks(self) -> dict:
        public_jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(self._private_key.public_key()))
        return {"keys": [{**public_jwk, "kid": self.key_id, "alg": "ES256", "use": "sig"}]}

    def token(self, **claims: object) -> str:
        payload = {
            "iss": ISSUER,
            "aud": "authenticated",
            "sub": "user-1",
            "exp": int(time.time()) + 3600,
            **claims,
        }
        payload = {name: value for name, value in payload.items() if value is not None}
        return jwt.encode(payload, self._private_key, algorithm="ES256", headers={"kid": self.key_id})


def chat_stream_body(pieces: list[str], usage: tuple[int, int] | None = (10, 5)) -> str:
    """An OpenAI-format stream: one chunk per piece, then (optionally) the usage chunk, then [DONE]."""
    lines = [f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n" for piece in pieces]
    if usage:
        lines.append(f"data: {json.dumps({'choices': [], 'usage': {'prompt_tokens': usage[0], 'completion_tokens': usage[1]}})}\n")
    lines.append("data: [DONE]\n")
    return "\n".join(lines) + "\n"


@dataclass
class FakeWorld:
    """What every outside service answers. Change the fields to make a service busy, broken or slow."""

    signing_key: SigningKey = field(default_factory=SigningKey)
    groq_status: int = 200
    groq_pieces: list[str] = field(default_factory=lambda: ["Hel", "lo"])
    groq_usage: tuple[int, int] | None = (10, 5)
    cloudflare_status: int = 200
    cloudflare_pieces: list[str] = field(default_factory=lambda: ["From ", "cloudflare"])
    groq_stt_status: int = 200
    cloudflare_stt_status: int = 200
    kokoro_status: int = 200
    requests: list[httpx.Request] = field(default_factory=list)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    def requests_to(self, host: str) -> list[httpx.Request]:
        return [request for request in self.requests if request.url.host == host]

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host = request.url.host
        if host == "kids.supabase.test":
            return httpx.Response(200, json=self.signing_key.jwks())
        if host == GROQ_HOST and request.url.path.endswith("/chat/completions"):
            return self._stream(self.groq_status, self.groq_pieces, self.groq_usage)
        if host == GROQ_HOST:
            return self._json(self.groq_stt_status, {"text": "xin chao", "duration": 12.5})
        if host == CLOUDFLARE_HOST and request.url.path.endswith("/chat/completions"):
            return self._stream(self.cloudflare_status, self.cloudflare_pieces, (20, 10))
        if host == CLOUDFLARE_HOST:
            result = {"text": "xin chao", "transcription_info": {"duration": 30.0}}
            return self._json(self.cloudflare_stt_status, {"result": result, "success": True})
        if host == KOKORO_HOST:
            return httpx.Response(self.kokoro_status, content=b"RIFF....WAVE", headers={"content-type": "audio/wav"})
        raise AssertionError(f"unexpected request to {request.url}")

    @staticmethod
    def _stream(status: int, pieces: list[str], usage: tuple[int, int] | None) -> httpx.Response:
        if status != 200:
            return httpx.Response(status, json={"error": "fake"})
        return httpx.Response(
            200, content=chat_stream_body(pieces, usage).encode(), headers={"content-type": "text/event-stream"}
        )

    @staticmethod
    def _json(status: int, body: dict) -> httpx.Response:
        return httpx.Response(status, json=body)
