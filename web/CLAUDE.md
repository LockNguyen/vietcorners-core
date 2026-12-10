# The web feature pattern

`web/` is the TypeScript package `@vietcorners/core`. Each folder is one feature, and every one has the same
files. The pattern check (`scripts/check_pattern.py`) fails the build when a file is missing.

```
web/<name>/
  CLAUDE.md          the contract (headings below)
  index.ts           the ONLY public entry: everything an app may use is exported here
  <part>.ts(x)       private files, one job each; apps never import them directly
  <name>.test.ts(x)  tests of what index.ts exports, rendered with react-dom/server (no browser needed)
```

## Every feature behaves the same way
- **Apps import a feature by its path only:** `import { AppShell } from "@vietcorners/core/shell"`. Each
  feature is one entry in the root `package.json` `exports`.
- **Features talk to each other through `index.ts` only.** Reaching into another feature's private files is a bug.
- **No app-specific code.** Apps pass what differs (text, colors, callbacks) in as props or options.
- **Styling is CSS variables only**, named `--vc-<feature>-<thing>` (e.g. `--vc-shell-bar-height`). Apps change
  how it looks by setting those variables, never by overriding the structure.
- **Every network call goes through `client`**, which handles timeouts, retries and log lines in one place.

## The contract: every feature's `CLAUDE.md` has these headings
`## What it does` · `## Inputs and outputs` · `## How to test` · `## Pitfalls`

Inputs and outputs list every export of `index.ts` and every CSS variable.
