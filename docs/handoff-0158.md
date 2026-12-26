# Handoff for #0158: Sprint01

**December 25, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who leads Sprint01, and starts with a session that knows nothing. The epic #0158 has the demo, the turns, who builds what, and what we cut first. Each story has its own card. Here is
only what the cards do not say. [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md) have the rest. Delete this file when the sprint is done.

## Where it stands

- **Turns 1 to 5 are built and merged.** One can play a whole battle in Unreal, with everything that the epic asks for. Turn 6 is only #0192, the strict checks for our C++ in Unreal. The last comments on the cards say what the next reader needs. A battle plays inside the built game in Unreal, and gives the same answers as outside.
- **Terry gave the word for everything up to the end of the sprint,** #0164 to #0167. #0167 was in turn 6 first, and is `Sprint01-T05-S02` now, because the laptop worked on it together with #0166. Only something fatal stops the work. Nobody waits until Terry has played: whatever only a person
  can judge goes onto #0181, PSC005, which is the demo at the end.
- **#0168 waits** for agentspace 1.15, in Needs Terry. Its host needs MSVC 14.50 and the .NET Framework SDK 4.8.1 too.
- **Mara's session is archived.** Terry asks for a new one when PSC010 begins. She has written down what she would ask about each story, in
  [her notes](<L7-L8 Review/L7 - 2026-12-25 - Sprint Planning.md>). **Read that table before you brief an agent,** because the questions help whoever builds it too.

## The host

**From turn 3 on, the host is a Large, m9g.2xlarge, with 8 processors and 32 GB.** Terry wanted the right size once only the laptop builds. Turns 1 and 2 had an XL.

- Run `nproc` first. If it does not say 8, tell Terry before you start an agent.
- It is a new host, so do what [handoff.md](handoff.md#a-new-host) says about one.
- It is enough for the architect, and for one agent who changes something in Rust.
- **Before PSC010, ask Terry for the size again.** An XL, m9g.4xlarge, with 16 processors, is enough for reading and for the hunt. If the cleanup (#0171) gets about five stories at a time, that takes a 2XL, m9g.8xlarge, with 32 processors
  and 128 GB.

## Turns 3 to 6

All four stories go to the session on the laptop, one after the other. It begins the next one on top of its own branch, while the architect still reads the last one.

- **The big question is whether agents can make a battle look good** without the editor and with only text in the repository. #0164 is the first story that can say something about it.
- **What Unreal draws comes from `scene` and `changes`,** and what a click means from `click`. When something is missing there, it gets changed in Rust, and nobody works around it in C++.
- **The camera and the orders are in files of their own,** so that #0165 and #0166 could be worked on side by side.
- **Count for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen):** 2 cards in a row found nothing, #0139 and #0094.
- **When you review, try mistakes on purpose yourself.** In turns 1 and 2, that found missing tests in the work of three of the five agents.

## The session on the laptop

It is called "Xpired #0159: a box in Unreal, one command", runs at Opus/high, and gets all stories in Unreal, one after the other. Terry has turned on Remote Control for it, so
`SendMessage` reaches it directly. It sees nothing of what you say to Terry.

- **What it may push:** our own text files, to a branch of its own. Terry said yes to that on December 25, 2026. A built game goes nowhere, and #0178 has what that would take.
- **Nothing of Epic's gets into the repository.** Look at the files that resemble Epic's templates before the first push, because a push cannot be taken back.
- **"Python timing" fails there now and then,** at 0.5 to 0.8 seconds. For Sprint01, Terry allows it to push its Unreal branches all the same. All other checks have to pass.
- The keeper runs tests on Windows when you ask, in a worktree of its own. Tell both of them when one measures times.

Terry says that the laptop is always in play, so nobody has to agree on a time first. It has 14 cores and 64 GB of memory. Only its graphics card is weak, so the lowest settings are right, and `scalability 0` worked in the first try.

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
