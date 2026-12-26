# Handoff for PSC010: read the new code, each alone

**December 26, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect and for Mara, our L7. Both start with a session that knows nothing. The card is #0172, and [AGENTS.md](../AGENTS.md#after-every-sprint) has all ceremonies. Delete this file when PSC010 is done.

**Nothing in here says what is wrong with the code, and that is on purpose.** Neither of the two may hear from the other, or from this file, where to look.

## What happens, in one minute

Mara and the architect read all code of Sprint01, each alone, and write down what they would change. When both are finished, and not before, both lists go on #0172. Each also leaves a short list on #0169, called "Look here first", for the hunt for weak
tests. Nobody changes any code. What gets changed is decided later, in the meeting with Terry (#0173).

**It comes before the demo, only this once.** The demo (#0181) is on hold, because agentspace needs the whole laptop until its version 1.15 is installed there. Terry said on December 26, 2026, that we read first. After PSC010, the usual order counts
again: PSC020 waits for the demo, unless Terry says something else.

## Before anybody reads

1. **Ask Terry for the host.** `nproc` says 4 today, and #0172 wants 16: an XL, m9g.4xlarge. Two people build and test at the same time. The keeper does the change when Terry has said yes.
2. **Ask Terry for a session for Mara,** at Opus/xhigh, on the same host. Her first message is [below](#the-first-message-for-mara).
3. On a new host, do what [handoff.md](handoff.md#a-new-host) says. Then move #0172 to In Progress.
4. Mara gets a worktree of her own, so that nobody reads a file while the other one tries something in it: `git worktree add --detach ../mara main`. The architect gets one too, `../architect`. Whoever breaks something on purpose does that there, and
   puts it back.

## What there is to read

The sprint began after `7d1d198`. This shows everything that came since, without the saved battles for tests:

```bash
git diff --stat 7d1d198 main -- . ':!*.jsonl' ':!docs' ':!viewer'
```

About 16,500 lines are new, and 2,300 are gone, not counting the web page. Whoever reads from the inside out always knows the part that the next one rests on:

| Order | Part | New lines | Where | What it does |
| --- | --- | --- | --- | --- |
| 1 | Sim engine | 270 | `engine/src` | Buildings that kill everybody inside (#0139), glass and grenades (#0094), shots out of the dark (#0190) |
| 2 | The same in Python | 280, much of it moved | `src/xpired` | The witness. `choices.py` is what is left of `games.py` |
| 3 | `SimMediator` and Adapter | 1,000 | `engine/mediator/src`, `engine/adapter` | How a program in C++ gets its answers (#0160) |
| 4 | Scene | 1,300 | `engine/scene/src` | What there is to draw, each event in words, and what a click means (#0162) |
| 5 | Unreal | 4,500 | `unreal/Source` | The game itself (#0159, #0161, #0164 to #0167, #0192) |
| 6 | Checks of the game | 3,400 | `unreal/*.py` | Builds it, plays it, and compares what it shows |
| 7 | Tests in Rust and C++ | 5,000 | `engine/*/tests`, `engine/tests` | |
| 8 | Tests and programs in Python | 700 | `tests`, `check.py` | |
| 9 | The program for profiles | 130 | `engine/examples/profile` | Where the time goes (#0104) |

- **Read whole files, and not the differences.** The architect has read every difference before it was merged. This time, the question is another one: does it all fit together, and would somebody new understand it?
- **The documents are not a part of it.** PSC050 (#0170) has them. A comment in the code is.
- **Unreal cannot be built here.** The laptop belongs to agentspace, and our host has the wrong processor. `check.py` checks the format of the C++ and runs Cppcheck, and no more. Pictures of the game are attached to #0164 to #0167.
- [How Xpired is built](architecture.md) and [the glossary](glossary.md) come before any code, and [WRITING.md](../WRITING.md) says for whom comments are.

## How to write down a finding

Each one is short, and says:

- **Where:** the file and the name of the function, without a line number.
- **What:** what is wrong, or what could be simpler.
- **Why it matters:** what goes wrong one day, or who trips over it. "I would do it in another way" is no finding.
- **How sure:** seen in a test or by trying, or only read.
- **How much work,** roughly: minutes, an hour, or a story of its own.

Put the ones that matter most first. Say also what is good and has to stay, because the cleanup could break it.

## How both stay alone

- **The architect writes into a file outside of the repository,** `/home/ubuntu/psc010/architect.md`. Mara writes into her notes, as always, in the folder [L7-L8 Review](<L7-L8 Review>), in her worktree, and does not commit before both are done.
- **Neither reads the file of the other.** The architect does not ask Mara about the code, and answers only her questions about how something is started.
- **#0172 and #0169 get nothing before both are finished,** because either of them could read it there. Mara says "finished" and nothing else. Then the architect puts both lists on the cards, Mara's word for word, and commits her notes.
- If a mistake turns up that breaks a battle or a save for a player, whoever finds it tells Terry at once. That is worth more than being alone.

## Where the rest stands

- **`main` is clean and pushed,** and every story is built and merged, apart from #0168. The last full `check.py` on Linux/arm64 passed on `c0b3add`, and only documents changed after that. The fingerprints were right on this host.
- **Not checked on Windows yet:** everything since `6392a75`, which are #0104, #0136 and #0192. #0170 has the list.
- **The laptop is taboo.** No build, no test and no message that starts one, neither to the session that builds Unreal nor to the keeper.
- **#0168 (Windows host) and #0193 (Linux host for our C++)** wait for agentspace 1.15. Its board is **read only** for us, and #0567 there is the card for the disks that we asked for.
- **Terry has not answered one question:** whether those who write C++ for Unreal work right on the build box. The architect plans with yes.
- [The handoff for the sprint](handoff-0158.md) has the demo, and what comes after the ceremonies.

## The first message for Mara

Terry starts her session with this:

```text
You are Mara, the L7 principal of Xpired, in /home/ubuntu/xpired. Read AGENTS.md, then docs/handoff-psc010.md, then every file in "docs/L7-L8 Review",
the newest one first. Then do your half of PSC010 (#0172): read all code of Sprint01 alone, in your own worktree, and write down what you would change.
Do not read the comments on #0172 and #0169, and do not read /home/ubuntu/psc010 or /home/ubuntu/s01. Change no code. Ask me when you miss something.
When you have finished, say so to the architect and to me, without saying what you found.
```

## Done when

- Both lists of findings are on #0172, and both lists "Look here first" on #0169.
- Mara's notes are committed, and both worktrees are gone.
- #0172 is in Ready For Review, #0174 is right, and this file is deleted.
