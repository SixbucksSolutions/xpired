# ADR0001 · Aggressively strict but sane linting and compiler warnings

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A linter reads code without running it, and reports what looks like a mistake. A type checker does the same for types, and a
formatter puts the code into one style. A compiler, which turns code into a program, warns about what it can translate but
does not trust. All of them have hundreds of rules that can be on or off. How strict should ours be?

## Decision

**Every finished rule is on that adds more value than work, in every language that we use.** We start with all of them on, and turn
one off only when what it reports in our code costs more work than it is worth. That is what "strict but sane" means.

Terry, December 24, 2026: "We want to be as aggressively strict as possible without going masochistic."

**The same holds for the warnings of a compiler, and each of them MUST stop the build.** Either we turn a warning off, or
a comment in the code makes an exemption. Terry, December 25, 2026: "I want same rules. Highest set we can use that still adds
more value than work. Compiler warning should fail the build. We either need to change compiler warnings or use comments to
exempt our code with a supremely good reason. True in both Rust and C++."

| Language | Linter | Formatter | Type checker | Compiler |
| --- | --- | --- | --- | --- |
| Python | ruff | ruff | pyright, in strict mode | None |
| TypeScript | Oxlint. For rules that have to know the type of something, it uses `oxlint-tsgolint`. | Prettier | TypeScript 7 | TypeScript 7 |
| Rust | Clippy | rustfmt | The compiler | rustc |
| C++ | clang-tidy and Cppcheck | clang-format | The compiler | g++ on Linux, and MSVC on Windows |

> **Note, December 26, 2026:** The web page is deleted, and with it all of our TypeScript, HTML and CSS, Oxlint, Prettier and `play.ps1`. What this
> document says about them is about the time before.

Python has no compiler that warns. The nearest thing are the warnings that it prints while a program runs, and each of those
makes a test fail (`filterwarnings` in [`pyproject.toml`](../../pyproject.toml)).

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

- It MUST say why, right beside it. In Python, Rust and C++, that looks like this. `S603`, `print_stdout` and
  `cppcoreguidelines-pro-type-reinterpret-cast` are the names of the rules. The first one warns that a program is started with
  something that a stranger may have typed. The last one warns that a pointer to one thing is used as a pointer to another. Its name
  may be shortened with a `*`.

  ```python
  done = subprocess.run(  # noqa: S603  Nothing here comes from outside
  ```

  ```rust
  #[expect(clippy::print_stdout, reason = "A command line prints")]
  ```

  ```cpp
  // NOLINTNEXTLINE(*-pro-type-reinterpret-cast): There is no other way to get a wrong pointer
  made = reinterpret_cast<XpiredAdapter*>(&nothing);
  ```

- It SHOULD be as small as it can be. One line is better than a whole file, and a file is better than the whole project.

**A stop for the impossible is right, and gets an exemption.** Clippy does not like `expect`, `panic!` and
`unreachable!`. That makes it easier to go on quietly with a default, and then a wrong battle goes on without a word. So
where something cannot happen unless our own code has a mistake, the code MUST stop, with an exemption that says why it
cannot happen. This is only for what no caller can cause. A bad setup, a damaged save or an order that is not allowed
MUST stay an ordinary error.

### What this means for our tools

- Each language MUST have a linter, a formatter and, where one exists, a type checker. Each of them, and each compiler, MUST
  start from its strictest setting, with every finished rule on.
- Rules that are not finished MAY stay off. Ruff calls those "preview", Clippy and Oxlint call them "nursery", and clang-tidy
  calls them "alpha".
- Warnings from the code of others, such as the headers of Unreal or of the system, do not count.
- Other files get what takes no extra work: Prettier also formats HTML, CSS and JSON, ruff also checks the scripts that
  draw pictures, and clang-format also formats C#. We have only three short files in C#, which tell Unreal how to build the
  game. A linter for them would need .NET and the build tool of Unreal, and that is more work than it is worth. Nothing checks
  `play.ps1`, the script that starts the game on Windows.
- Rust: [`.cargo/config.toml`](../../.cargo/config.toml) makes a warning stop every build and every test. While you try something out,
  `CARGO_BUILD_WARNINGS=warn` in front of a command turns that off for this one command.

## Why

A checker finds a kind of mistake once, and then keeps finding it for free. That matters more here than usual, because the
rules of the game change often.

Most projects start with a short list of rules, and then nobody learns what the missing ones would have found. When we first
turned everything on, it found a function with 16 branches, which nobody can keep in their head, and a class that got some of
its fields only after it was made, so that it was not complete at first. Both were real, and both are fixed. It also
wanted a docstring on every test. That was no mistake, so we turned it off.

**Why Oxlint for TypeScript?** Most projects use ESLint. It needs an extension for TypeScript, `typescript-eslint`, and
version 8.77 of that works only with TypeScript below 6.1. We use TypeScript 7, and Oxlint already works with it.

**Why does our C++ look like Unreal's?** Almost all of it is written for Unreal, which has a style of its own: tabs, braces on lines of
their own, and `Type* Name`. Its macros and its examples are written that way. Two styles would be one more thing to think
about, so the few files outside of `unreal` follow it too. Names are not a part of that. Unreal wants `BeginPlay`, and
the Adapter has names as in Rust, such as `xpired_ask`.

**Why two linters for C++?** We wrote 42 small files with one mistake or one bad smell in each. clang-tidy noticed 38 of them, and
Cppcheck 29, among them 3 that clang-tidy had missed. But clang-tidy needs every header, and those of Unreal are only on a computer with Unreal. So
[`unreal/tidy.py`](../../unreal/tidy.py) runs it on our code for Unreal, as a part of `unreal/build.py`. Cppcheck goes on
without the headers, and still found memory that is used after it was given back. So it can look at our code for Unreal on every
computer. We tried two more, and they found nothing that these and the compilers had missed: `-fanalyzer` of g++, and
`/analyze` of MSVC.

## When to reopen

- New versions of these tools bring new rules. Ask the same question about each one when it arrives. That does not reopen
  the decision. The versions are pinned, so new rules arrive only in a commit that moves to a new version, and never by surprise.
- Reopen it if we have more exemptions than problems that the rules find, or if Oxlint does not work with a new version of
  TypeScript.
