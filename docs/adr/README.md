# Our big decisions

An **ADR**, short for architecture decision record, writes down one big decision: what we asked, what we decided, why,
and what we did not choose. The code shows what we do. It cannot show what we tried, or why the obvious way was not
good enough. Read the one about the part that you are going to change.

| ADR | What it is about | Read it before you |
| --- | --- | --- |
| [0001](0001-strict-sane-linting.md) | How strict our linters and compilers are | Turn a lint rule or a warning off |
| [0003](0003-python-engine-as-witness.md) | Why every rule is written twice | Change a rule of the game |
| [0004](0004-map-format.md) | How a map is described | Read a saved map, or add a kind of ground or obstacle |
| [0005](0005-sight-with-real-heights.md) | How Python works out quickly who sees whom | Touch `sight.py` |
| [0006](0006-old-saves-keep-working.md) | What happens to old saves when the game changes | Change a rule, or what a save looks like |
| [0007](0007-rust-for-the-wave-2-engine.md) | Why the sim engine is in Rust, and what it may not do | Write code in `engine`, or add a library |
| [0008](0008-secret-seeds-and-chacha20.md) | Why the seed is secret, and where random numbers come from | Touch anything that rolls dice |
| [0009](0009-direct3d-on-windows.md) | Why the game draws with Direct3D and not with Vulkan | Think about Vulkan |
| [0010](0010-a-scale-model-in-real-light.md) | How the game is going to look | Change anything that a player sees in a battle |

There is no 0002 any more. It was about an earlier way to work out sight, and 0005 took its place. We do not use a
number twice.

## How to read one

- **"Accepted"** means that it holds now. Terry, who started Xpired and has the last word, agreed to it.
- **MUST** has no exceptions. **SHOULD** is a strong default: you need a good reason to do something else, and you
  write it down. **MAY** is up to you. The block of text about key words near the top of each says the same in the
  words of a standard.
- **"When to reopen"** says what would have to happen before we think about the decision again. If you believe that it
  has happened, or that a decision is wrong, say so. Nobody has to be right alone, and an ADR can change.
- **A number such as #0074** is a card on [our board](../glossary.md#card).
