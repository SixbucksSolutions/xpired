# Handoff for #80: Sprint Planning

**December 24, 2026, in the evening**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who plans the next sprint with Terry and Mara, on the morning of December 25, 2026. #80 says what Terry wants to know. Here is only what
the cards do not say. Everything else is in [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md). Delete this file when #80 is done.

## The question

Terry asks on the card: what meaningful chunk of work can be done, and **what does the live demo have to show or prove?** Begin with the second one. Whoever knows what the
demo has to prove can say of every card whether it belongs in the sprint.

**Nothing is decided.** Terry wants no promises for a sprint before it is planned. Everything in Backlog is a candidate, and nothing in there has been promised to anybody.

## What we know now, and did not know this morning

- **Unreal is decided,** and Terry has confirmed it twice (#150). As soon as it can do what the web page does, the page goes (#136).
- **Showing a battle in Unreal is the easy half, and it works.** Seed 2645 played on Terry's laptop, made of boxes, at 51 to 60 frames per second.
- **The hard half is untouched.** None of our Rust code runs in Unreal, and nobody has given an order there. Mara and the architect both said that this comes first: click a tile, the
  `SimMediator` decides, and somebody walks. Both know that of each other, so ask Mara what speaks against it, and not only whether she agrees.
- **The camera matters more than expected.** From high up, nobody could follow the battle. From low down, it was clear at once. #80 has Mara's five ideas.

## What has to be answered before anybody can plan the Unreal part

Nobody has worked on these yet. Do not answer them alone and present the result, because each one changes how large the sprint gets.
Do not take the computers that we have today as a limit either: [AGENTS.md](../AGENTS.md#work) says to ask for what would help.

1. **Who builds it, and where?** Our hosts are Linux on Arm. The Unreal Editor is on Terry's laptop, which is Windows with Intel Arc graphics of 4 GB. The desktop has a hardware
   failure. Agents have built nothing on the laptop so far, and Terry works on it.
   **Terry offers a host of its own for Unreal,** with Arm or x86-64 processors, and with a better graphics card. Then agents could work in Unreal without taking over the
   laptop. Find out before the meeting, because nobody has checked any of it:
   - Does the editor run on Linux with Arm processors, or only with x86-64?
   - Which hosts with a graphics card can the keeper lease, and what do they cost in an hour?
   - How does Unreal get there? The download for Linux probably needs Terry's account at Epic, and only Terry logs in.
   - How do we see the picture: in a window from afar, or only as pictures and films that Unreal saves?
   - The game is for Windows in the end, so something still has to be tried on a real Windows computer.
2. **How does Unreal reach the `SimMediator`?** As a library inside the game, or as a small program beside it that it talks to? [ADR0007](adr/0007-rust-for-the-wave-2-engine.md) has what
   it looked at, and [ADR0006](adr/0006-old-saves-keep-working.md) wants a library for each version of the sim engine later (#56). For the web page, #74 wants a small server in Rust,
   and that could be the program beside it.
3. **What goes into this repository?** It is public. An Unreal project has large files that are not text, and Epic's license says what may be shared.
4. **How do we test it?** The most weak tests of the last hunt were in the `SimMediator`, because nothing else checks her. The same will be true of everything in Unreal.

What is on the laptop already: Unreal Engine 5.9, Rust 1.101.0, and an installer and a command prompt of Visual Studio. Nobody has checked which version of the Microsoft C++ compiler
is there, and which one Unreal 5.9 wants.

The start page of Unreal 5.9 says that it "brings AI agents into your workflow", with an "expanded Unreal MCP". Nobody has read more than that. If agents can work in the editor through that,
the answer to the first question changes. So look it up before the meeting.

## Cards that Terry may ask about

- **#86 can be closed.** #131 solved it, and only Terry can move it.
- **#88 is the next change of a rule,** and the first one that counts for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen). It also has the decision that a team does not notice a
  death that nobody saw.
- **#139 is not decided:** does everybody die who is inside when a building collapses? It is Terry's idea. After seeing a roof come down in Unreal, Mara is for it.
- **#103 and #140 were first in line for the next paydown.** #103 has to come before #132.
- **#157 waits for the desktop.**
- **#156 is a small one:** a test that Mara found missing.

Every sprint also has [its ceremonies](../AGENTS.md#work).

## How the last sprint was planned, because it worked

- **An epic with a closed list.** Whatever somebody finds on the way goes to Backlog, unless Terry calls it a P0. #79 is the example.
- **Turns.** A story is named T03-S02: turn 3, slot 2. The stories of one turn do not touch the same files, and the next turn waits for this one. The epic says why each story is where it is.
- **A staffing plan on the epic:** which model and effort, how many processors, and which files belong to whom.
- **Terry gives the word** for each turn, or for all of them at once.

How long the agents worked on it, on six processors each: 25 to 40 minutes for each of the four hunts, 24 for #131, 32 for #96, 12 for #135 and 28 for #137. The architect needs time on top of that
to read every line, run all checks again and try a mistake that the agent did not try. With five agents at once, that was what the others waited for.

## The meeting

- Terry, Mara and the architect. The architect passes on every message word for word, in both directions, unless Terry writes to Mara directly.
- **Mara** begins with [her last notes](<L7-L8 Review/L7 - 2026-12-24 - results of the tech debt paydown.md>). Her session is archived, under the title "Mara: L7 review for #79". Wake it if it
  still exists, and otherwise start a new one at Opus/xhigh. Ask her for her own idea of the sprint before she hears that of the architect.
- One topic at a time: a few sentences, what speaks against it, one question.
- It needs no large host. If the sprint begins right after the meeting, tell the keeper early which one it needs.

## If somebody wants to show Unreal again

The script and the recording are on #150, and in Downloads on the laptop. Terry opens the project `XpiredFirstLook`, and then an agent can drive it with the computer-use tools:

- Ask for `unrealeditor.exe`, and then for full control. Unreal draws its own buttons and takes no clicks in the background.
- Type a command into "Enter Console Command", wait 2 seconds, and press Return as an action of its own. A longer text gets pasted, and does not run by itself.
- Run `scalability 0` first. Then run the script, with the folder of the user in the place of `NAME`: `py "C:/Users/NAME/Downloads/xpired_first_look.py"`.
- The chat window comes back to the front between two calls and covers Unreal. The background tools can take pictures all the same, about six in a second.
- Nothing has to be saved when Unreal closes.

## Done when

- Everybody can say in one sentence what the demo at the end of the sprint proves.
- There is an epic with its stories, in the order in which they are built, and a staffing plan.
- Terry, Mara and the architect are satisfied, and Terry has said so.
- This file is gone, and [handoff.md](handoff.md) says what comes next.
