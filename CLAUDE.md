# vietcorners-core

Shared building blocks for every VietCorners app: AI services (Python, one container each) and one TypeScript
package, `@vietcorners/core`. Apps keep only what is unique to them. The why: `docs/adr/0001-one-shared-core.md`.

## #1 rule: textbook examples
- Every folder of the same kind looks the same. Read one service and you know them all; read one web feature and
  you know them all. A new folder copies its pattern exactly. If the pattern does not fit, change the pattern
  (and every folder that follows it) instead of making one exception.
- The simplest, most conventional code. Obvious names, small files, one job per file. Comment *why*, not *what*.
- Nothing app-specific lives here. If only one app needs it, it stays in that app.

## Where to go
| Task | Read first |
|---|---|
| Understand the whole system | `docs/architecture.md` |
| Add or change a service (`services/<name>/`) | `services/CLAUDE.md` |
| Add or change a web feature (`web/<name>/`) | `web/CLAUDE.md` |
| See how an app uses the core / try a change in a browser | `demo/CLAUDE.md` |
| Deploy, or claim the second VM | `deploy/CLAUDE.md` |
| Why something is the way it is | `docs/adr/` |
| Change the pattern check | `scripts/CLAUDE.md` |

## Rules for every change
- **Nothing blocks.** Services only ever wait on the network. A model runs in its own service, never in the gateway.
- **Contracts stay true.** Every folder's `CLAUDE.md` is its contract (what it does, inputs and outputs, how to
  test, pitfalls). Update it in the same change as the code. `docs/architecture.md` too when the shape changes.
- **Hard-to-reverse decisions get an ADR** in `docs/adr/`: only when it is hard to reverse, surprising, and a real
  trade-off.
- **The pattern check must pass:** `python scripts/check_pattern.py`. CI runs it on every pull request.
- Never put secrets in code. Services read them from environment variables, listed in each contract.
