# Handoff for #0158: Sprint01

**December 25, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who leads Sprint01, and starts with a session that knows nothing. The epic #0158 has the demo, the turns, who builds what, and what we cut first. Each story has its own card. Here is
only what the cards do not say. [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md) have the rest. Delete this file when the sprint is done.

## Where it stands

- **Nothing has been built.** Every story is in Ready For Work, apart from #0168, which waits for agentspace 1.15 in Needs Terry.
- **You need Terry's word for turn 1.** It may be in the prompt that you began with. If it is not there and not on #0158, ask.
- **The keeper is waiting for Terry** before it installs two things on the laptop: MSVC 14.50 and the targeting pack for .NET Framework 4.8. #0159 needs them. Ask the keeper whether they are there, and which versions.
- **Mara's session is archived.** Terry asks for a new one when PSC010 begins. She has written down what she would ask about each story, in
  [her notes](<L7-L8 Review/L7 - 2026-12-25 - Sprint Planning.md>). **Read that table before you brief an agent,** because the questions help whoever builds it too.

## The host

**Turns 1 to 6 get one host: XL, m9g.4xlarge, with 16 processors and 64 GB.** Terry wants one size for all turns, and approves it with the keeper. It is larger than needed in turns 3 to 6, when only the
laptop builds.

- Run `nproc` first. If it does not say 16, tell Terry before you start an agent.
- It is a new host, so do what [handoff.md](handoff.md#a-new-host) says about one.
- **Before PSC010, ask Terry for the size again.** The XL is enough for reading and for the hunt. If the cleanup (#0171) gets about five stories at a time, that takes a 2XL, m9g.8xlarge, with 32 processors
  and 128 GB.

## Turn 1

| Story | Where | What to know before you brief it |
| --- | --- | --- |
| #0160, the Adapter | Usual host | The card leaves open whether Unreal gets a static library or a DLL. [ADR0006](adr/0006-old-saves-keep-working.md) wants one sim engine for each version later, which speaks for a DLL. Let the agent bring both to you, with what speaks against each. A panic in the Adapter itself needs a `catch_unwind` of its own, because the `SimMediator` catches only those of the sim engine. |
| #0139, everybody inside dies | Usual host | It changes `Blast` in `engine/src/choices.rs`, which is the preview of a grenade. The web page has to keep working, and `viewer/src/collapse.ts` works out by itself where people and markers land. So the page needs the smallest change that makes its tests right again, and nothing more. |
| #0159, a box in Unreal | Terry's laptop | Its comments have what the web says about agents in Unreal, and how to look into the editor. Nothing of the Unreal project is pushed before Terry has decided what may go into a public repository. |

- **#0160 and #0139 run side by side,** each in a worktree of its own. Give each agent 6 processors, `taskset -c 0-5` and `taskset -c 6-11`, and keep
  12 to 15 for yourself, so that you can review and run the checks while they build.
- **They touch different files, with one trap.** #0139 raises both `FORMAT`s and writes all saved battles again. So the test of the Adapter SHOULD compare with what Rust answers at that moment, and not with a file.
- **When you review #0160, try mistakes on purpose yourself.** The hunt for weak tests comes only after the demo, and by then Unreal is built on top of the Adapter.
- **#0139 is the first card that counts for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen).** Write on it what the comparison with Python found.

## The session on the laptop

You cannot start it from here. Terry or the keeper does, in the checkout of Xpired on the laptop. All stories in Unreal go to this one session, one after the other.

1. Ask the keeper to start it for #0159, and to raise it to Opus/high before it does anything. A session that the keeper starts gets Sonnet/medium.
2. Its brief says what every agent is told, with one difference: it pushes its own branch, and only that one, because you cannot see its files otherwise.
3. Talk to it with `SendMessage`. It sees nothing of what you say to Terry.

Terry says that the laptop is always in play, so nobody has to agree on a time first. It has 14 cores and 64 GB of memory. Only its graphics card is weak, so the lowest settings are right, and `scalability 0` worked in the first try.

## After turn 2

#0161 is the point where we stop and decide. Bring Terry the numbers, what speaks for going on, and what speaks against it. If we go on, ask whether #0074 can be archived.

## What I learned today

- **Count before you say how often something happens.** Mara and I both told Terry that bots bring buildings down. In 2,000 battles, it happened twice.
- **Do not pass on a gap from an old text without checking it.** I told Terry that nobody had run Linux/amd64. The keeper had, a few minutes after that text.
- **Ask Terry before you plan around something that is missing.** We nearly planned a sprint without Unreal, because no host was ready. The laptop had been fine all along.
- **Look at a finished plan once more against the code.** Mara found eight things that way, after everybody had said yes.

## The board

- A new card can be created only in Backlog and in Ready For Work. For another lane, create it there and move it.
- The priority of a card cannot be lower than that of a card that it holds up. To lower several, lower all of them in one call.
- Comments cannot be changed later. When one is wrong, post a correction.

## Done when

- Terry has won or lost a whole battle in Unreal, and the save replays the same outside.
- What still counts in here has moved to [handoff.md](handoff.md) or to a card, and this file is gone.
