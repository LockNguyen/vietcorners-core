"""
What it does:   The errors the gateway answers with a status code, one class per status.
Concept:        Any module raises one of these; app.py has a single handler that turns it into the JSON reply.
Why this design: The status table in services/CLAUDE.md lives in one place, and the logic modules stay free of
                FastAPI. The message is what the client sees, so it never holds the user's text or a secret.
Inputs/Outputs: A short message -> an exception with `status_code`.
Common pitfalls: Do not put a provider's error text or any user input in a message: it is sent to the client.
"""


class GatewayError(Exception):
    status_code = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadInput(GatewayError):
    status_code = 400


class Unauthorized(GatewayError):
    status_code = 401


class TooLong(GatewayError):
    status_code = 422


class RateLimited(GatewayError):
    status_code = 429


class Unavailable(GatewayError):
    """Temporary trouble: the client should try again."""

    status_code = 503
