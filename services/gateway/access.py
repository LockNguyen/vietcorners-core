"""
What it does:   The gate every route but /health passes: check the token, then the per-user limit.
Concept:        One object holding the authenticator and the limiter. It returns the `Caller` and notes the app on
                the request log.
Why this design: Routes stay thin (`caller = await access.check(request, "llm")`), and the order is always the same: an
                unknown caller is refused with 401 before anything about them is counted.
Inputs/Outputs: The request -> `Caller`, or Unauthorized (401), Unavailable (503), RateLimited (429).
Common pitfalls: Ask for the caller before reading the body, so a stranger's upload is never parsed.
"""

from fastapi import Request

from auth import Authenticator, Caller
from errors import RateLimited
from limits import RateLimiter
from requestlog import info_of


class Access:
    def __init__(self, authenticator: Authenticator, limiter: RateLimiter):
        self._authenticator = authenticator
        self._limiter = limiter

    async def check(self, request: Request, route: str) -> Caller:
        caller = await self._authenticator.authenticate(request.headers.get("authorization"))
        info_of(request).app = caller.app
        if not self._limiter.allow(route, caller.app, caller.user_id):
            raise RateLimited("Too many requests, slow down.")
        return caller
