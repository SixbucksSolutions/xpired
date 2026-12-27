# Handoff for #0158: Sprint01

**December 25, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who leads Sprint01, and starts with a session that knows nothing. The epic #0158 has the demo, the turns, who builds what, and what we cut first. Each story has its own card. Here is
only what the cards do not say. [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md) have the rest. Delete this file when the sprint is done.

## Next: the demo

**PSC010 is done.** It came first, only this once, because the demo has to wait for the laptop. What Mara and the architect found in the code is on #0172, and where to look for weak tests is on #0169. [The architect's notes](<L7-L8 Review/Architect - 2026-12-26 - PSC010, the code of Sprint01.md>) say what to bring to the meeting.

**The hunt for weak tests (#0169) is done too,** by Mara and the architect together. What got through is on the card, and in the folder [L7-L8 Review](<L7-L8 Review>). It gets corrected in the cleanup (#0171), in the stories #0195 to #0201. Mistakes in the C++ for
Unreal wait for the Windows host of #0168, or for the laptop.

**Then Terry plays what the sprint has built.** That is PSC005, and #0181 is its card, with every question that only a person can answer. The architect
asks one thing at a time, and writes down what Terry says, word for word, on #0181.

**On hold since December 26, 2026:** agentspace needs the whole laptop until its version 1.15 is installed there. Until then, Xpired MUST NOT run anything on it: no build, no test and no demo.

**Before Terry starts,** the architect asks the session on the laptop whether `.claude/worktrees/demo-2` is ready. It was to be built overnight from main, in which every battle begins with the
chosen soldier in the middle. If it is not there, `.claude/worktrees/demo` works too, and is from main at `03e5f66`. In that one, a battle can begin with the camera on a corner of the map, so
zoom out with the wheel first. Nobody builds in a folder in which Terry plays.

The game starts in PowerShell on the laptop, with the mouse on the large monitor. It takes the right half of it:

```powershell
cd C:\Projects\XSpired\.claude\worktrees\demo-2
uv run python unreal/start.py --show hut
```

| Step | Start it with | What to do | What to ask Terry |
| --- | --- | --- | --- |
| 1, about 2 minutes | `--show hut` | `G`, aim at the hut, click, answer the question, `Enter`. | Was the warning clear? Is it fair that everybody inside dies? |
| 2, about 1 minute | `--show last-shot` | Shoot at the alien in the house | Does the camera show who shoots at whom? |
| 3, about 10 minutes | Nothing | A whole battle, until somebody has won | Is it fun? Was there a moment when you did not know what to do? |

A button at the bottom shows everything that one can do now. [playing.md](playing.md#keys) has all keys. Quitting is always safe, because the game saves after every order.

**After the demo,** the ceremonies go on in the order of their numbers, one after the other, and #0174 keeps track.

## Where it stands

- **All seven turns are built and merged.** Terry added the seventh on December 26, 2026: the small program that makes profiles (#0104), and the end of the web page (#0136). One can play a whole battle in Unreal, with everything that the epic asks for. The last comments on the cards say what the next reader needs.
- **PSC022 (#0187) is done,** and docs/speed.md has the numbers. PSC024 (#0188) needs the game, so it runs on the Windows host of #0168.
- **#0168 has begun.** Terry approved one Windows host for builds and tests on December 26, 2026, and the keeper has been asked for it. It begins as a g6.4xlarge, because Terry's login at Epic needs the desktop, and
  can change to another type later, such as an m8a.4xlarge for builds. Until it is there, only the laptop can build the game. #0193, a second host with Linux for our C++, is OBE.
- **Mara has read the code of the sprint,** and her list is in [her notes](<L7-L8 Review/L7 - 2026-12-26 - PSC010, the code of Sprint01.md>). Terry talks to her through the architect, who passes on every message
  word for word.
- **Terry had many ideas for later that day:** enemies that act more cleverly at a higher level (#0185), research about real squads (#0186), and arcs that show from where danger comes (#0191). They are in Backlog, and #0175 has
  what Terry said about the next sprint.

**The web page is gone** since December 26, 2026 (#0136). Terry wants no half measures there: whatever we miss without it gets built in Unreal. So #0074, the web page on Rust, is OBE.
In an older checkout, `viewer/node_modules` and `viewer/dist` stay behind, and then `test_links.py` fails. Delete the folder `viewer` there.

## The host

**Since the evening of December 26, 2026, it is a new one:** a Small, m9g.large, with 2 processors and 8 GB. That is enough to talk and to write. Ask for a Medium or more before anybody writes or reviews code.
The old host is gone, with everything that was not in Git.

- Run `nproc` first. If it says something else, look at what [handoff.md](handoff.md#a-new-host) says about a new host.
- All checks together take about a minute with 16 processors, and seven and a half with 2. On the new host, all of them passed, and the fingerprints were right.
- The checkout is on a disk of its own, `/data/d`. The start disk has less than 4 GB left, so keep everything large off it.
- If the cleanup (#0171) gets about five stories at a time, that takes a 2XL, m9g.8xlarge, with 32 processors and 128 GB. Ask Terry for it.

## What counts for everything in Unreal

- **What Unreal draws comes from `scene` and `changes`,** and what a click means from `click`. When something is missing there, it gets changed in Rust, and nobody works around it in C++.
- **Whether agents can make a battle look good without the editor** is only half answered. The one on the laptop says: clear and readable, yes. Beautiful, with real models and light, no.
- **Count for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen):** 3 cards in a row found nothing, #0139, #0094 and #0190.
- **When you review, try mistakes on purpose yourself,** and look at the pictures. The review found two keys that no test had noticed: N for no began a new battle, and Esc ended the game while one aimed.
- **A message to the session on the laptop arrives only when its turn has ended.** On December 25, it got ten of them at once. So send one list, and not many messages.

## The session on the laptop

It is called "Xpired #0159: a box in Unreal, one command", runs at Opus/high, and gets all stories in Unreal, one after the other. Terry has turned on Remote Control for it, so
`SendMessage` reaches it directly. It sees nothing of what you say to Terry.

- **What it may push:** our own text files, to a branch of its own. Terry said yes to that on December 25, 2026. A built game goes nowhere, and #0178 has what that would take.
- **Nothing of Epic's gets into the repository.** Look at the files that resemble Epic's templates before the first push, because a push cannot be taken back.
- **"Python timing" failed there now and then,** and Terry allowed it to push its Unreal branches all the same. Those tests loaded battles in Python for the web page, and are gone with it. What is
  left is called "Time to load" and is about Rust, so all checks have to pass now.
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
