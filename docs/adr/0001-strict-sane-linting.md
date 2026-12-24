# ADR0001 · Aggressively strict but sane linting

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A linter reads code without running it, and reports what looks like a mistake. A type checker does the same for types, and a
formatter puts the code into one style. All of them have hundreds of rules that can be on or off. How strict should ours be?

## Decision

**Every finished rule is on that adds more value than work, in every language that we use.** We start with all of them on, and turn
one off only when what it reports in our code costs more work than it is worth. That is what "strict but sane" means.

Terry, December 24, 2026: "We want to be as aggressively strict as possible without going masochistic."

| Language | Linter | Formatter | Type checker |
| --- | --- | --- | --- |
| Python | ruff | ruff | pyright, in strict mode |
| TypeScript | Oxlint. For rules that have to know the type of something, it uses `oxlint-tsgolint`. | Prettier | TypeScript 7 |
| Rust | Clippy | rustfmt | The compiler |

### What this means for you

Run this before every push. It runs all of them, and all tests. Every check MUST pass, and a warning MUST fail the check, the
same as an error:

```bash
uv run check.py
```

When a rule reports something, ask one question: **is it a real mistake?**

| What the rule reports in all of our code | What happens to the rule |
| --- | --- |
| Nothing | It MUST stay on. It costs nothing, and may find something tomorrow. |
| At least one real mistake | It SHOULD stay on. Correct the mistake, and make exemptions for the reports that are none, as below. Turn it off only when those are so many that they cost more than such a mistake. |
| Only what is no mistake | It SHOULD be turned off. |

Code MUST NOT be made harder to read only to satisfy a rule. When a rule is good and wrong in one place, make an exemption
for that place:

- It MUST say why, right beside it. In Python and Rust, that looks like this. `S603` and `print_stdout` are the names of the rules.
  The first one warns that a program is started with something that a stranger may have typed.

  ```python
  done = subprocess.run(  # noqa: S603  Nothing here comes from outside
  ```

  ```rust
  #[expect(clippy::print_stdout, reason = "A command line prints")]
  ```

- It SHOULD be as small as it can be. One line is better than a whole file, and a file is better than the whole project.

**A stop for the impossible is right, and gets an exemption.** Clippy does not like `expect`, `panic!` and
`unreachable!`. That makes it easier to go on quietly with a default, and then a wrong battle goes on without a word. So
where something cannot happen unless our own code has a mistake, the code MUST stop, with an exemption that says why it
cannot happen. This is only for what no caller can cause. A bad setup, a damaged save or an order that is not allowed
MUST stay an ordinary error.

### What this means for our tools

- Each language MUST have a linter, a formatter and, where one exists, a type checker. Each of them MUST start from its
  strictest setting, with every finished rule on.
- Rules that are not finished MAY stay off. Ruff calls those "preview", and Clippy and Oxlint call them "nursery".
- Other files get what takes no extra work: Prettier also formats HTML, CSS and JSON, and ruff also checks the scripts that
  draw pictures. Nothing checks `play.ps1`, the script that starts the game on Windows.

## Why

A checker finds a kind of mistake once, and then keeps finding it for free. That matters more here than usual, because the
rules of the game change often.

Most projects start with a short list of rules, and then nobody learns what the missing ones would have found. When we first
turned everything on, it found a function with 16 branches, which nobody can keep in their head, and a class that got some of
its fields only after it was made, so that it was not complete at first. Both were real, and both are fixed. It also
wanted a docstring on every test. That was no mistake, so we turned it off.

**Why Oxlint for TypeScript?** Most projects use ESLint. It needs an extension for TypeScript, `typescript-eslint`, and
version 8.77 of that works only with TypeScript below 6.1. We use TypeScript 7, and Oxlint already works with it.

## When to reopen

- New versions of these tools bring new rules. Ask the same question about each one when it arrives. That does not reopen
  the decision. The versions are pinned, so new rules arrive only in a commit that moves to a new version, and never by surprise.
- Reopen it if we have more exemptions than problems that the rules find, or if Oxlint does not work with a new version of
  TypeScript.
