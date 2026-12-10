"""
What it does:   Tests auth.py: a token signed by a test key passes, and every way of being wrong gives 401.
Concept:        The keys are made here with `cryptography`; a MockTransport serves their JWKS.
Why this design: Signature, issuer, audience, expiry and key id are each a separate way to let a stranger in, so
                each has its own test.
Inputs/Outputs: pytest-asyncio.
Common pitfalls: Test that the JWKS is cached (one fetch for many tokens) and refetched only for an unknown kid.
"""

import httpx
import pytest

from auth import Authenticator
from errors import Unauthorized, Unavailable
from fakes import SigningKey


class Jwks:
    """Serves one app's keys and counts how often they were fetched."""

    def __init__(self, key: SigningKey):
        self.key = key
        self.fetches = 0
        self.status = 200

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.fetches += 1
        assert request.url.path == "/auth/v1/.well-known/jwks.json"
        return httpx.Response(self.status, json=self.key.jwks())


class Clock:
    def __init__(self):
        self.seconds = 0.0

    def __call__(self) -> float:
        return self.seconds


@pytest.fixture
async def setup():
    key = SigningKey()
    jwks = Jwks(key)
    clock = Clock()
    async with httpx.AsyncClient(transport=httpx.MockTransport(jwks.handler)) as client:
        authenticator = Authenticator({"kids": "https://kids.supabase.test"}, client, now=clock)
        yield authenticator, key, jwks, clock


async def test_a_valid_token_gives_the_app_and_user(setup):
    authenticator, key, _, _ = setup

    caller = await authenticator.authenticate(f"Bearer {key.token(sub='user-42')}")

    assert (caller.app, caller.user_id) == ("kids", "user-42")


@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://elsewhere.test/auth/v1"},
        {"aud": "anon"},
        {"exp": 1},
        {"sub": None},
    ],
    ids=["wrong issuer", "wrong audience", "expired", "no subject"],
)
async def test_a_token_with_wrong_claims_is_refused(setup, claims):
    authenticator, key, _, _ = setup

    with pytest.raises(Unauthorized):
        await authenticator.authenticate(f"Bearer {key.token(**claims)}")


async def test_an_unknown_key_id_is_refused(setup):
    authenticator, _, _, _ = setup
    stranger = SigningKey(key_id="someone-elses")

    with pytest.raises(Unauthorized):
        await authenticator.authenticate(f"Bearer {stranger.token()}")


async def test_a_bad_signature_is_refused(setup):
    authenticator, _, _, _ = setup
    forger = SigningKey(key_id="key-1")  # same kid, different key pair

    with pytest.raises(Unauthorized):
        await authenticator.authenticate(f"Bearer {forger.token()}")


@pytest.mark.parametrize("header", [None, "", "Basic abc", "Bearer ", "Bearer not-a-token"])
async def test_a_missing_or_malformed_header_is_refused(setup, header):
    authenticator, _, _, _ = setup

    with pytest.raises(Unauthorized):
        await authenticator.authenticate(header)


async def test_keys_are_fetched_once_and_cached(setup):
    authenticator, key, jwks, _ = setup

    for _ in range(3):
        await authenticator.authenticate(f"Bearer {key.token()}")

    assert jwks.fetches == 1


async def test_an_unknown_key_id_refetches_but_not_more_than_once_per_interval(setup):
    authenticator, key, jwks, clock = setup
    await authenticator.authenticate(f"Bearer {key.token()}")
    stranger = SigningKey(key_id="rotated")

    for _ in range(3):  # a flood of unknown kids right away
        with pytest.raises(Unauthorized):
            await authenticator.authenticate(f"Bearer {stranger.token()}")
    assert jwks.fetches == 1

    clock.seconds += 31
    with pytest.raises(Unauthorized):
        await authenticator.authenticate(f"Bearer {stranger.token()}")
    assert jwks.fetches == 2


async def test_a_rotated_key_is_picked_up(setup):
    authenticator, key, jwks, clock = setup
    await authenticator.authenticate(f"Bearer {key.token()}")
    new_key = SigningKey(key_id="rotated")
    jwks.key = new_key
    clock.seconds += 31

    caller = await authenticator.authenticate(f"Bearer {new_key.token()}")

    assert caller.app == "kids"


async def test_unreachable_keys_give_unavailable_not_unauthorized(setup):
    authenticator, key, jwks, _ = setup
    jwks.status = 500

    with pytest.raises(Unavailable):
        await authenticator.authenticate(f"Bearer {key.token()}")

