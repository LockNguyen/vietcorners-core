"""
What it does:   Writes exactly one log line per request: route, app, status, provider, milliseconds, sizes.
Concept:        An ASGI middleware wraps every request. Routes fill in a `RequestInfo` (who, which provider, how much
                came in); the middleware adds the status, the time and the bytes sent, once the body has gone out.
Why this design: One place writes the line, so every route (including streamed ones and errors) logs the same way.
                It is a plain ASGI middleware, not Starlette's BaseHTTPMiddleware, so it sees every byte as it is
                sent: the line is written after the LAST one, so the time of a streamed reply is the whole stream,
                and a client that leaves mid-stream is still logged.
Inputs/Outputs: `RequestInfo` on `request.state.info`; one line on the `gateway.request` logger, like
                `request route=/llm app=kids status=200 provider=groq ms=912 bytes_in=640 bytes_out=1380`.
Common pitfalls: Never put the user's text, audio, token or user id in `RequestInfo`: it is logged.
"""

import logging
import time
from dataclasses import dataclass

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("gateway.request")

NOT_APPLICABLE = "-"


@dataclass
class RequestInfo:
    app: str = NOT_APPLICABLE
    provider: str = NOT_APPLICABLE
    bytes_in: int = 0


def route_of(scope: Scope) -> str:
    """The route's pattern, never the raw path: a path can be anything a stranger typed."""
    route = scope.get("route")
    return route.path if route else "unmatched"


class RequestLogMiddleware:
    def __init__(self, app: ASGIApp):
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # /health is called by Docker every 30 s: logging it would bury the real requests.
        if scope["type"] != "http" or scope["path"] == "/health":
            await self._app(scope, receive, send)
            return

        started = time.monotonic()
        info = RequestInfo()
        scope.setdefault("state", {})["info"] = info  # the routes read it as `request.state.info`
        status = 500  # what the client gets if the app fails before it answers
        bytes_out = 0

        async def counting_send(message: Message) -> None:
            nonlocal status, bytes_out
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                bytes_out += len(message.get("body", b""))
            await send(message)

        try:
            await self._app(scope, receive, counting_send)
        finally:
            logger.info(
                "request route=%s app=%s status=%d provider=%s ms=%.0f bytes_in=%d bytes_out=%d",
                route_of(scope),
                info.app,
                status,
                info.provider,
                (time.monotonic() - started) * 1000,
                info.bytes_in,
                bytes_out,
            )


def info_of(request: Request) -> RequestInfo:
    return request.state.info
