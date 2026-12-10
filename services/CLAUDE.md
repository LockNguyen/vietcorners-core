# The service pattern

Every folder in `services/` is one container with one job, and every one has the same files. The pattern check
(`scripts/check_pattern.py`) fails the build when a file is missing.

```
services/<name>/
  CLAUDE.md          the contract (headings below)
  Dockerfile         python:3.12-slim, non-root user, EXPOSE 8000, HEALTHCHECK on /health
  requirements.txt   pinned versions
  requirements-dev.txt  `-r requirements.txt` plus the test tools, so the image holds no test code
  pytest.ini         `pythonpath = .` and `testpaths = tests`, so tests import the flat modules as uvicorn does
  .dockerignore      keeps `.venv` and `tests` out of the image
  config.py          every number and setting, each with the reason above it; secrets from env vars only
  app.py             FastAPI routes only: parse the input, call a plain function, return the result
  <job>.py           the logic, one file per job (e.g. providers.py, quotas.py), named for what it does
  tests/
    test_<job>.py    one test file per module
```

## Every module starts with the same header
```python
"""
What it does:   ...
Concept:        ...
Why this design: ...
Inputs/Outputs: ...
Common pitfalls: ...
"""
```

## Every service behaves the same way
- **`GET /health`** returns `{"status": "ok"}`. The Dockerfile's `HEALTHCHECK` and compose use it.
- **Routes are thin.** `app.py` holds no logic, so every route reads the same: validate → call → return.
- **Nothing blocks the event loop.**
  - Routes are `async def`, and outbound calls use one shared `httpx.AsyncClient` per service.
  - A model call (CPU-heavy) runs off the event loop with a fixed thread count, so `/health` always answers.
  - A blocking client inside an async route is a bug, and a test catches it.
- **Errors map to status codes the same way everywhere:**

  | Situation | Status |
  |---|---|
  | Bad input | 400, or 422 when too long |
  | Missing or wrong token | 401 |
  | Temporary trouble (a provider is busy or out of quota, a timeout) | 503: "try again" |
  | Our own bug | 500 |
- **Logging:** one line per request: route, status, timings, sizes. Never the user's text or audio.
- **Only the gateway is reachable from outside.** Other services listen only on the internal Docker network.
- **Compose:** `restart: unless-stopped`, a `cpus:` limit, and a `healthcheck`. That way one service's crash or
  load never takes down another.

## The contract: every service's `CLAUDE.md` has these headings
`## What it does` · `## Inputs and outputs` · `## How to test` · `## Pitfalls`

Inputs and outputs list every route, every environment variable, and every service it calls.
