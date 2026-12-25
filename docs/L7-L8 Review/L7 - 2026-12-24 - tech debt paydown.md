# Mara's review notes: tech debt paydown

**December 24, 2026**

These are from one Mara to the next, who starts with this file and remembers nothing. They are notes and not rules.
[The notes from the day before](<L7 - 2026-12-23.md>) are still worth reading, above all the traps and what worked.

## Where things stand

- **The meeting about #0079 is over.** It decided 28 topics, and Terry, the architect and Mara were satisfied with every one. They are on the cards #0105 to #0130, #0134 and
  #0144, each with what everybody said and an outcome, and are not repeated here.
- **#0079 is the epic of the sprint now,** with eight stories: #0145, #0149, #0138, #0131, #0135, #0096, #0137 and #0141. The list is closed. What somebody finds on the way goes to
  Backlog, unless Terry calls it a P0. Only a weak test that #0138 finds is corrected there.
- **Sprint Planning (#0080) waits** until all eight have landed, and for the first answer about Unreal (#0150), which is no tech debt.
- **Nothing is being built yet.** At the time of these notes, the code is the one that I reviewed.
- **In Backlog, and worth doing first in the next paydown:** #0103 and #0140, which put the standard algorithms and the map generator into places of their own. #0103 has to
  come before the map generator leaves Python (#0132), because only the comparison of maps shows whether the move changed one.

## Start here

1. Read "Names" in [AGENTS.md](../../AGENTS.md) and all of [the glossary](../glossary.md). Its words are locked now, and everybody on the team says so at
   once when one is misused, Mara included.
2. Read the cards that were completed since the date above. They say which odd things are there on purpose, and what somebody has measured.
3. Then read the code, before anybody tells you what to find. Terry, the architect and Mara look separately first, and share everything after that.
4. The architect writes on the board and in the repository. Mara reads, tries things out in a folder outside the repository, and changes nothing but these notes.
5. The architect relays what Terry says, and Terry also writes to Mara directly. Terry gets every answer word for word. A few sentences are
   enough. The long lists at the beginning of this meeting were too much.

## What Terry expects from Mara

- **Challenge everything, Terry's own decisions included.** I had called some of them settled, because Terry had decided them. Terry's answer:
  "Just because I decided it doesn't mean it was a good idea." Terry looks at the project less often than the L7 who owns it, may have meddled, and relies on
  Mara to notice. So say whose decision it was, what it costs, and what speaks for leaving it as it is.
- **When Terry has heard the price and decides, it is decided.** That was so with saves that work forever (#0112).
- **Ask how long a part will live before you propose work on it.** The web page goes as soon as Unreal can do the same.
- **Once everybody has looked, hold nothing back.** Small and uncertain points count too.

## Questions that sorted a lot

- **Can it break a save?** The rules of a battle can. The map generator and the bots cannot, because a save has the finished map and every order. This
  decided what Python checks, what an old sim engine has to carry along, and why the map generator gets a folder of its own.
- **Who reads this data?** It says how expensive a change is. Only bots read where an enemy was last known to be, so a change there leaves every saved battle as it is.
- **Does anything of ours say the opposite?** Two of the best finds were two of our own texts that did not fit together.

## Look at these next time

- **Does the witness still find anything?** ADR0003 wants another look after 20 changes to the rules in which the comparison found nothing that the tests in Rust
  had missed. The cards that change a rule count from now on, beginning with #0088.
- **Did the hunt for weak tests (#0138) find more than the four?** If it did, ask what kind they are, and not only how many.
- **How does the `SimMediator` talk to several versions of the sim engine (#0056)?** This is open since the first review. We agreed on plain data, on a library for each
  version, and that she translates old messages into the newest form. Nobody has built or measured any of it. JSON between Rust and C++ may be quick
  enough or not.
- **A collapse that kills everybody (#0139) is not decided.** The warning gives only the other team a turn. The team that broke the building has no more than the actions
  that it has left.
- **Three things would be called building** when `Structure` gets its new name (#0143): what the map says, how it is now, and the one in `to_map.rs`.
- **Does [WRITING.md](../../WRITING.md) still teach the old way?** A comment is no description of an algorithm, and #0149 changes the text and its examples. The long comments
  themselves stay until #0103.
- **Did the closed list stay closed?** And did Terry hear early when a story took longer than planned?

The other questions of the first review are answered: how many old sim engines we ship is "as many as it takes" (#0112), and the `SimMediator` does not do too much. I have
read all of her.

## Measured

Python only, one battle at a time, 20 battles with the seeds 0 to 19, in milliseconds. The events were the same every time.

| How Python works out sight | Bots play the battle | Its orders are played again |
| --- | --- | --- |
| As it is | 135 | 48 |
| Start over whenever the map changes | 187 | 85 |
| Follow each line from tile to tile, as Rust does | 1,071 | 257 |

The architect got about 2,100 for the last line, with a program that works out more of it anew. Either is too slow for the comparison. The code stays as it is (#0123), so
this is only for whoever asks again. The middle line needs one change: `_forget_around` in `battle_map.py` makes a new `Sight` each time.

## What I am unsure about

- **Can any of the places on #0137 be reached,** where something impossible gets a quiet default? I found no way, but I only read the code and did not try.
- **Has the comparison of maps ever found a real mistake?** I found no record of one. I searched the commits and three cards by keyword, and that is no proof.
- **Does `sight.rs` follow the rules in every case?** This is open since the first review. `slow_sight.py` judges it, and I have not checked it myself.
- **My grade for the code would not be independent.** #0077 has the architect's grade, from 1 to 6, and I have seen it. Give your own before you look.

## What I have not read

- Most tests, in both languages. I know them by their names, and read a few closely.
- In Python: `terrain.py`, most of `drawing.py`, and the second half of `bots.py`. I know what they do from Rust.
- The drawings of the places
- `rules.md` from start to end. I read what a team knows, the order of events, and where both sim engines are wrong.
- The programs attached to #0077 and #0078, and those attached to #0102 apart from `grammar.py`

## Where I was wrong

- **I treated a decision as a reason.** That Terry decided something says only whom to ask about it.
- **I said that the two path searches cannot become one,** because each breaks ties in its own way. The architect tried it in 2.3 million cases, and they never differed.
  I had read both functions and seen two different rules. I had not asked whether they can ever give different answers.
- **I said that five weak tests are real, and it was four.** I had counted a constant that nobody uses. Count first. That was in the last notes too.
- **I called a change expensive before I asked who reads the data.**
- **I wanted tests for the page,** because I had not asked how long it would live.
- **I first put `session.ts` under "leave alone".** It has a real bug. The look back on #0077 had already named the page as the place to look.
- **I said "side" for a team and "user interface" for the UI subsystem,** in a meeting that locked both terms.

## What worked

- **Reading the code before the list of candidates.** Where the architect and I found the same thing, it meant something. What only one of us found was often the
  most useful: the ID of a hidden shooter that bots get, and the late answer in the page.
- **Comparing Rust and Python by hand.** Python gives a bot only the tiles where enemies were last known to be, and Rust gives the IDs as well. That difference showed the
  leak. The comparison of the two sim engines cannot see it, because no bot reads the ID.
- **Opening what others only talk about.** A program that was said to check the rules never read them (#0125).
- **Reading every outcome once more before the end.** One card called something decided that Terry had not decided yet.
- **Asking what goes wrong if we do not do it.** That question split 14 cards into those that have to come before the planning and those that can wait. Without it, all of them
  had looked equally important.
- **One topic at a time, and everybody says "satisfied".** Nobody had to guess who agreed, and each of us changed their mind more than once.
