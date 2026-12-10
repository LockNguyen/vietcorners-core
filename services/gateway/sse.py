"""
What it does:   Turns an opened chat reply into Server-Sent Events: `data: {"text": ...}` per piece, then
                `data: {"done": true, "provider": ...}`, or `data: {"error": "busy"}` if the stream breaks.
Concept:        One event is one `data:` line of JSON and a blank line.
Why this design: The format is the client's contract (web/client), so it lives in one small file that is easy to
                compare with it. By the time a stream runs, the 200 is sent, so a failure can only be an event.
Inputs/Outputs: `OpenedChat` -> async iterator of event strings.
Common pitfalls: Do not raise out of the stream after the 200: the client would see a dropped connection, not "busy".
"""

import json
from collections.abc import AsyncIterator, Mapping

from llm import OpenedChat, StreamInterrupted


def event(payload: Mapping[str, str | bool]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def stream_events(chat: OpenedChat) -> AsyncIterator[str]:
    try:
        async for piece in chat.pieces:
            yield event({"text": piece})
    except StreamInterrupted:
        yield event({"error": "busy"})
        return
    yield event({"done": True, "provider": chat.provider_name})
