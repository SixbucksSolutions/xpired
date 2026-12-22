# Xpired agent instructions

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

Read the [README](README.md) for the plan and the design. Decisions are
recorded in [docs/adr](docs/adr).

## This repository is public

It is part of Terry's professional portfolio. Conversation can be as salty as
Terry likes, but swearing and crude jokes MUST NOT reach a file, a commit
message, a pull request or a board card. Read the staged changes for language
before every push.

The game is called **Xpired**: part "inspired", part "expired". The local
folder keeps its older name, `XSpired`.

## Work

- Work is tracked on the **Xpired** localswim board. New cards start in
  Ready For Work, and move to In Progress when someone starts them.
- `./check.ps1` runs every linter, type checker and test. It MUST pass before
  a push. [ADR0001](docs/adr/0001-strict-sane-linting.md) sets how strict the
  tools are.
- Tools SHOULD be the newest stable release: uv, ruff, pyright, Python 3.15.x,
  TypeScript 7.x and the rest. `typescript-eslint` does not support TypeScript 7
  yet, so the viewer uses Oxlint with `oxlint-tsgolint`, plus Prettier.

## Engine rules

- The engine MUST NOT depend on the viewer or know how a battle is drawn.
- A battle MUST have exactly one seed. The same setup and orders MUST produce
  the same events.
- Rules MUST use whole numbers. Another language has to be able to reproduce
  every result exactly.
- A computer-controlled squad MUST use only what its own side knows.
- After changing `src/xpired/events.py`, run `uv run xpired types`. When old
  recordings can no longer be read, raise `FORMAT` there and in
  `viewer/src/recording.ts`.
