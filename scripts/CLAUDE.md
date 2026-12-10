# scripts

## What it does
- `check_pattern.py` keeps every folder looking the same.
- It checks the root `CLAUDE.md` size, every service, every web feature, every contract, and every markdown link.
- CI runs it on every pull request.

## Inputs and outputs
- Input: none. It reads the repo it lives in.
- Output: one problem per line, like `services/gateway: missing app.py`.
- Exit code 1 if there are problems. Otherwise it prints `Pattern check passed.` and exits 0.
- Uses the standard library only. Tests need `pytest`.

## How to test
- Run the check: `python scripts/check_pattern.py`
- Run the tests: `python -m pytest scripts -q`
- Each check has tests that build a small fake repo in `tmp_path`.
- One test runs every check on the real repo.
- `test_demo_migration.py` fails when the demo's database migration is no longer a copy of `web/auth/schema.sql`.

## Pitfalls
- Changing the pattern means changing three things in the same change: `services/CLAUDE.md` or `web/CLAUDE.md`, `check_pattern.py`, and its tests.
- Folders starting with `.` or `_` under `services/` and `web/` are skipped. They are caches.
- Links in fenced code blocks are not checked. Links in inline code are not special: write paths in backticks, not as links.
