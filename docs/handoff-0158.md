# Handoff for #0158: Sprint01

**December 25, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who leads Sprint01, and starts with a session that knows nothing. The epic #0158 has the demo, the turns, who builds what, and what we cut first. Each story has its own card. Here is
only what the cards do not say. [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md) have the rest. Delete this file when the sprint is done.

## Where it stands

- **Turn 1 is built and merged:** the Adapter (#0160), everybody inside dies (#0139), the preview that knows the glass (#0094, which Terry took in as Sprint01-T01-S04) and the
  box in Unreal (#0159). The last comments on the cards say what the next reader needs.
- **Turn 2 is under way,** with Terry's word: #0161 on the laptop, and #0162 and #0163 on our usual host, in worktrees of their own. #0168 waits for agentspace 1.15, in Needs Terry.
- **Mara's session is archived.** Terry asks for a new one when PSC010 begins. She has written down what she would ask about each story, in
  [her notes](<L7-L8 Review/L7 - 2026-12-25 - Sprint Planning.md>). **Read that table before you brief an agent,** because the questions help whoever builds it too.

## The host

**Turns 1 to 6 get one host: XL, m9g.4xlarge, with 16 processors and 64 GB.** Terry wants one size for all turns, and approves it with the keeper. It is larger than needed in turns 3 to 6, when only the
laptop builds.

- Run `nproc` first. If it does not say 16, tell Terry before you start an agent.
- It is a new host, so do what [handoff.md](handoff.md#a-new-host) says about one.
- **Before PSC010, ask Terry for the size again.** The XL is enough for reading and for the hunt. If the cleanup (#0171) gets about five stories at a time, that takes a 2XL, m9g.8xlarge, with 32 processors
  and 128 GB.

## Turn 2

| Story | Where | What to know before you brief it |
| --- | --- | --- |
| #0161, a battle in the built game | Laptop, the same session | The last comment on #0160 has a list of what to try. Nobody has loaded the DLL in Unreal yet. |
| #0162, what stands where | Usual host | `Blast` has `buildings` now, and no event says whose markers went when a building falls. |
| #0163, the comparison with `games.py` | Usual host | It has to notice a mistake on purpose, or nobody knows whether it can find anything. |

- **Give each agent on the usual host 6 processors,** `taskset -c 0-5` and `taskset -c 6-11`, and keep 12 to 15 for yourself.
- **Count for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen):** 2 cards in a row found nothing, #0139 and #0094.
- **When you review, try mistakes on purpose yourself.** In turn 1, that found tests missing in the work of two of the three agents.

## The session on the laptop

It is called "Xpired #0159: a box in Unreal, one command", runs at Opus/high, and gets all stories in Unreal, one after the other. Terry has turned on Remote Control for it, so
`SendMessage` reaches it directly. It sees nothing of what you say to Terry.

- **What it may push:** our own text files, to a branch of its own. Terry said yes to that on December 25, 2026. A built game goes nowhere, and #0178 has what that would take.
- **Nothing of Epic's gets into the repository.** Look at the files that resemble Epic's templates before the first push, because a push cannot be taken back.
- **"Python timing" fails there now and then,** at 0.5 to 0.8 seconds. For Sprint01, Terry allows it to push its Unreal branches all the same. All other checks have to pass.
- The keeper runs tests on Windows when you ask, in a worktree of its own. Tell both of them when one measures times.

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
