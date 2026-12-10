"""
What it does:   The shapes of what callers send to /llm and /tts, and the size checks on them.
Concept:        Pydantic checks the shape (400 when wrong); `check_*` functions check the sizes (422 when too long).
Why this design: A wrong shape is a bad request, but a request that is merely too big is a different problem to the
                client (it must shorten it), so the two get the two status codes in services/CLAUDE.md.
Inputs/Outputs: Parsed JSON -> `LlmRequest` / `SpeakRequest`; the check functions raise BadInput or TooLong.
Common pitfalls: Never echo the user's text in a message: error messages go back to the client and into logs.
"""

from typing import Literal, TypeVar

from pydantic import BaseModel, ValidationError

from config import DEFAULT_REPLY_TOKENS, MAX_MESSAGES, MAX_REPLY_TOKENS, MAX_TOTAL_CHARS, MAX_TTS_CHARS
from errors import BadInput, TooLong


Body = TypeVar("Body", bound=BaseModel)


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class LlmRequest(BaseModel):
    messages: list[Message]
    max_tokens: int = DEFAULT_REPLY_TOKENS


class SpeakRequest(BaseModel):
    text: str


def parse_body(model: type[Body], raw: bytes) -> Body:
    try:
        return model.model_validate_json(raw)
    except ValidationError:
        # The ValidationError quotes the input, which is the user's text, so it is not passed on.
        raise BadInput("The request is not in the expected shape.") from None


def check_llm_request(request: LlmRequest) -> None:
    if not request.messages or request.max_tokens < 1:
        raise BadInput("Send at least one message and a positive max_tokens.")
    if len(request.messages) > MAX_MESSAGES:
        raise TooLong(f"At most {MAX_MESSAGES} messages.")
    if sum(len(message.content) for message in request.messages) > MAX_TOTAL_CHARS:
        raise TooLong(f"At most {MAX_TOTAL_CHARS} characters in all.")
    if request.max_tokens > MAX_REPLY_TOKENS:
        raise TooLong(f"max_tokens is at most {MAX_REPLY_TOKENS}.")


def check_speak_request(request: SpeakRequest) -> None:
    if not request.text.strip():
        raise BadInput("Send some text to speak.")
    if len(request.text) > MAX_TTS_CHARS:
        raise TooLong(f"At most {MAX_TTS_CHARS} characters.")
