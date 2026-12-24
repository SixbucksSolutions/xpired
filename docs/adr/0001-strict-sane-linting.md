# ADR0001 · Aggressively strict but sane linting

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

How strict should Xpired's linters and type checkers be?

## Decision

Linting is aggressively strict but sane: every rule is on, and goes only when it
reports things in our code and none of them is a mistake. This covers the three
languages that Xpired is written in.

| Language | Linter | Formatter | Type checker |
| --- | --- | --- | --- |
| Python | ruff | ruff | pyright, in strict mode |
| TypeScript | Oxlint, with `oxlint-tsgolint` for rules that need types | Prettier | TypeScript 7 |
| Rust | Clippy, with every finished group on | rustfmt | The compiler |

- Each of them MUST have a linter, a formatter and, where one exists, a type
  checker. Each MUST start from its strictest setting, with every finished rule
  on. Rules a tool marks as preview or nursery MAY stay off.
- A rule MUST stay on if anything it reports in our code is a real mistake, or if
  it reports nothing. If it reports only what is no mistake, it SHOULD be turned
  off. Code MUST NOT be made harder to read only to satisfy a rule.
- Every exemption MUST state its reason beside it, in the configuration or on
  the line it covers.
- An exemption SHOULD be as narrow as it can be: one line before one file, and
  one file before the whole project.
- A warning MUST fail the check, the same as an error.
- Every check MUST pass before a push.

Other files get what is cheap: Prettier also formats HTML, CSS and JSON, and ruff also checks the scripts that
draw pictures. Nothing checks `play.ps1`.

## Why

A checker finds a class of mistake once and then keeps finding it. That matters
more here than usual, because the rules of the game change often.

Starting with everything on means each rule gets considered. Starting with a
short list means nobody learns what the missing rules would have caught. On the
first pass over the code, the full set found one function with 16 branches
and a class whose fields were set outside its constructor. Both are fixed.
It also asked for a docstring on every test, which was turned off.

ESLint is the usual choice for TypeScript, but `typescript-eslint` 8.77 supports
only TypeScript versions below 6.1. The viewer uses TypeScript 7, which Oxlint
already supports, including the rules that need type information.

## When to reopen

A tool upgrade can bring new rules. Decide on each one when it arrives, using
the same test. Reopen this decision if exemptions start to outnumber the
problems the rules find, or if Oxlint falls behind a TypeScript release.
