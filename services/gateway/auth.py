"""
What it does:   Turns `Authorization: Bearer <Supabase access token>` into a `Caller(app, user_id)`, or refuses it.
Concept:        Each app signs its users in with its own Supabase project (ADR 0004). The token's issuer names the
                project, the project's public keys (JWKS) prove the signature, and the claims prove it is for us.
Why this design: No secret lives in any browser, and the gateway needs only each app's Supabase address.
                The keys are fetched once per app and cached; a token naming an unknown `kid` refetches them (a
                rotated key), but at most once per JWKS_REFETCH_MIN_SECONDS. The issuer is read BEFORE the
                signature is checked, only to choose which keys to check against: the token is trusted only after
                the full check below, and an issuer that is not in APPS is refused first.
Inputs/Outputs: The Authorization header (or None) -> `Caller`, or Unauthorized (401), or Unavailable (503) when
                Supabase's keys cannot be fetched.
Common pitfalls:
  - Never log the token or the user id. The reason inside Unauthorized is for tests, the client sees "Unauthorized".
  - A project still signing with a shared HS256 secret fails here by design (ADR 0004): rotate to signing keys.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import httpx
import jwt

from config import (
    JWKS_CACHE_SECONDS,
    JWKS_FETCH_TIMEOUT_SECONDS,
    JWKS_REFETCH_MIN_SECONDS,
    SIGNING_ALGORITHMS,
    TOKEN_AUDIENCE,
)
from errors import Unauthorized, Unavailable

BEARER_PREFIX = "Bearer "
REQUIRED_CLAIMS = ["exp", "iss", "aud", "sub"]


@dataclass(frozen=True)
class Caller:
    app: str
    user_id: str  # only for the per-user rate limit; never logged


@dataclass(frozen=True)
class CachedKeys:
    keys: Mapping[str, jwt.PyJWK]  # by kid
    fetched_at: float


class Authenticator:
    def __init__(self, apps: Mapping[str, str], client: httpx.AsyncClient, now: Callable[[], float] = time.monotonic):
        self._app_by_issuer = {f"{address}/auth/v1": name for name, address in apps.items()}
        self._jwks_url_by_app = {name: f"{address}/auth/v1/.well-known/jwks.json" for name, address in apps.items()}
        self._client = client
        self._now = now
        self._cached: dict[str, CachedKeys] = {}

    async def authenticate(self, authorization: str | None) -> Caller:
        token = read_bearer_token(authorization)
        issuer, key_id = read_unverified(token)
        app = self._app_by_issuer.get(issuer)
        if app is None:
            raise Unauthorized("unknown issuer")
        key = await self._signing_key(app, key_id)
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=list(SIGNING_ALGORITHMS),
                audience=TOKEN_AUDIENCE,
                issuer=issuer,
                options={"require": REQUIRED_CLAIMS},
            )
        except jwt.InvalidTokenError as error:
            raise Unauthorized(type(error).__name__) from error
        return Caller(app=app, user_id=str(claims["sub"]))

    async def _signing_key(self, app: str, key_id: str) -> jwt.PyJWK:
        cached = self._cached.get(app)
        if cached is None or self._now() - cached.fetched_at >= JWKS_CACHE_SECONDS:
            cached = await self._fetch_keys(app)
        elif key_id not in cached.keys and self._now() - cached.fetched_at >= JWKS_REFETCH_MIN_SECONDS:
            cached = await self._fetch_keys(app)
        key = cached.keys.get(key_id)
        if key is None:
            raise Unauthorized("unknown signing key")
        return key

    async def _fetch_keys(self, app: str) -> CachedKeys:
        try:
            response = await self._client.get(self._jwks_url_by_app[app], timeout=JWKS_FETCH_TIMEOUT_SECONDS)
            response.raise_for_status()
            key_set = jwt.PyJWKSet.from_dict(response.json())
        except (httpx.HTTPError, ValueError, jwt.PyJWTError) as error:
            raise Unavailable("Sign-in check is not available, try again.") from error
        cached = CachedKeys(keys={key.key_id: key for key in key_set.keys}, fetched_at=self._now())
        self._cached[app] = cached
        return cached


def read_bearer_token(authorization: str | None) -> str:
    if authorization is None or not authorization.startswith(BEARER_PREFIX):
        raise Unauthorized("no bearer token")
    return authorization.removeprefix(BEARER_PREFIX).strip()


def read_unverified(token: str) -> tuple[str, str]:
    """The (issuer, kid) a token claims. Only used to pick the keys to verify with, never to trust the token."""
    try:
        header = jwt.get_unverified_header(token)
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.InvalidTokenError as error:
        raise Unauthorized("malformed token") from error
    issuer = claims.get("iss")
    key_id = header.get("kid")
    if not isinstance(issuer, str) or not isinstance(key_id, str):
        raise Unauthorized("token has no issuer or key id")
    return issuer, key_id
