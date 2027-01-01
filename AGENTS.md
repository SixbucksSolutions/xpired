# Xpired agent instructions

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

Read the [README](README.md) first, then [how Xpired is built](docs/architecture.md). [docs/rules.md](docs/rules.md)
has the rules of a battle, and [docs/adr](docs/adr) the decisions.

## This repository is public

It is part of Terry's professional portfolio. Conversation can be as salty as
Terry likes, but swearing and crude jokes MUST NOT reach a file, a commit
message, a pull request or a board card. Read the staged changes for language
before every push.

The game is called **Xpired**: part "inspired", part "expired". The local
folder keeps its older name, `XSpired`.

## Work

- Work is tracked on the **Xpired** localswim board. New cards go in Backlog or
  Ready For Work, with a priority from P0 to P5. Link a card to the ones it holds up with `blocks`.
- A card on a localswim board MUST be written as `#` and four digits, as in `#0074`, and never as `#74` or "card 74". That goes for
  every board and for everything that anybody writes: documents, code, cards, comments, commit messages and conversation.
- Cards MUST be worked in the board's triage order, which `localswim card
  triage-order` prints. A card moves to In Progress when someone starts it, and
  to Ready For Review when Terry can try it.
- The lane of a card says what has to happen next, and by whom:

  | Lane | What it means |
  | --- | --- |
  | Backlog | It says too little to be worked on, or Terry holds it back. Agents MAY create and edit cards here, and MUST NOT start the work. An agent that needs one of them done tells Terry which, and they talk about it. |
  | Ready For Work | Everything about it is clear, and it is on deck. |
  | In Progress | Somebody works on it. |
  | Needs Terry | An agent works on it and cannot go on without something that only Terry can give. That includes whatever waits for agentspace, because Terry owns it. This is before Ready For Review. |
  | Blocked | Neither an agent nor Terry can do anything now, for example while we wait for an answer to a bug that we reported to the makers of Unreal Engine 5. |
  | Ready For Review | The work is done, and Terry can try it. |
  | Completed | Terry has accepted it. |

- Whoever writes down a decision MUST correct the cards that it overtakes, in the same piece of work.
- Every card MUST say in its first line which host it needs, with a tag. Whoever writes the card writes that line too, as in
  `**HOST: #agentspacemedium, Medium, m9g.xlarge (Linux/arm64, 4 processors).**`. Work that needs the game in Unreal names Windows or the
  laptop there, because the game does not run on Arm. Before starting any card, an agent MUST compare the line with the host (`nproc`). If the host
  is too small, it MUST ask Terry before it starts.

  Work in which code is reviewed or written MUST have a medium host or a larger one. When it is not
  clear which size is right, an agent MUST ask for the larger one, because time is worth much more to
  Terry than what the host costs.

  | Tag | Agentspace host | Processors | Memory | What the lease asks for | For |
  | --- | --- | --- | --- | --- | --- |
  | `#agentspacexs` | XS, c9g.large | 2 | 4 GB | `--size xs` | Terry and the architect, only to talk |
  | `#agentspacesmall` | Small, m9g.large | 2 | 8 GB | `--size s --memory 8` | Terry and the architect, to plan or to write documents |
  | `#agentspacemedium` | Medium, m9g.xlarge | 4 | 16 GB | `--size m --memory 16` | Most work on code |
  | `#agentspacelarge` | Large, m9g.2xlarge | 8 | 32 GB | `--size l --memory 32` | Several agents who build and test |
  | `#agentspacexlarge` | XL, m9g.4xlarge | 16 | 64 GB | `--size xl --memory 64` | Long runs of many battles |
  | `#agentspace2xl` | 2XL, m9g.8xlarge | 32 | 128 GB | `--size 2xl --memory 128` | A turn in which about five agents build and test at once |

- The keeper takes the leases. Every lease MUST name its host and its platform. The host with Linux is `architect`, and the one with Windows is
  `gpu-desktop`. Another name gets a second host, which is empty and costs money. Every line that asks for a host with Linux MUST have the size and
  the memory from the table, and the disk with the repository. For a Medium, that is:

  ```bash
  agentspace lease create --project xpired --host architect --platform linux/arm64 --size m --memory 16 --disk xpired-git-repo:64 --wait
  ```

  For the host with Windows, it is:

  ```bash
  agentspace lease create --project xpired --host gpu-desktop --platform windows/amd64 --size xl --gpu l4 --wait
  ```

  - **Without `--memory`, a host from Small up gets only half of what the table says.** That is so since agentspace 1.16, and it counts for each lease
    anew.
  - **The name of the disk MUST be exactly that.** With another name, the host gets a second disk, which is empty and costs money.
  - If the work needs the graphics card, each lease for Windows MUST say `--gpu l4`, or the card is taken away.
  - [The guide of agentspace](https://github.com/SixbucksSolutions/agentspace/blob/main/docs/using-agentspace.md) has everything else that a lease
    can ask for.
- **A data disk is deleted for good when the last lease of its host ends, unless a release names it.** There is no backup and no way back. So **every**
  release MUST name each disk of the host, which is the one with the repository on `architect`, and `D:` and `E:` on `gpu-desktop`:

  ```bash
  agentspace lease release <id> --retain-data-dir xpired-git-repo
  agentspace lease release <id> --retain-data-dir D --retain-data-dir E
  ```

  - **A lease that runs out keeps nothing.** Whoever holds it MUST renew it or release it, with the names, before it ends. Waiting for an answer does
    not stop the clock.
  - A new data disk MUST be added to the release line of its host in the same piece of work.
  - Push your work. A disk is not a copy of anything.
- On a host with Linux, the repository is in `/data/xpired-git-repo/xpired`.
- Terry sees every host by its name, and what it costs. So whoever asks agentspace's keeper for one asks for this name too:
  `agentspace - project: xpired - Win/amd64 - #0168` for the host of a card, and `agentspace - project: xpired - Linux/arm64 - architect` for the
  one of the architect.

- **Every assumption about a limit on resources MUST be challenged.** That is a standing order from Terry, for every agent. An agent MUST NOT plan
  around something that it seems to lack, such as a larger host, another kind of processor, a graphics card, a program, a
  license or more agents, before it has asked for it. If something is not possible right now and would help, ask Terry, and say
  what it would bring and what it costs, as far as you know. Waiting and working around it usually cost more.
  A subagent asks whoever started it.
- [NOTICE.md](NOTICE.md) says who owns what, and thanks them. Whoever adds a library, a font, a tool or the name of a
  product of somebody else MUST add it there in the same piece of work, and MUST look up who owns it.
- Files that are by somebody else go into `vendored`, in a folder for each package in small letters, such as `vendored/typefaces/inter`. Each MUST
  have its license and a `README.md` that says on which day we took our snapshot, as in `2026-12-25`, which version it is, and where it is from.
  Nobody changes these files. `tests/test_vendored.py` checks all of that.
- `uv run check.py` runs every linter, type checker and test. It MUST pass before
  a push. A lint rule is on if it adds more value than work, and
  [ADR0001](docs/adr/0001-strict-sane-linting.md) says how we decide that.
- Instructions for agents go into this file, whichever AI they use, and there is no file for one vendor's tool. Claude
  Code reads this one by itself, from version 2.1.277 on. If a tool ever needs a file of its own, that file MUST hold
  exactly one link, to this one, and nothing else.
- An agent MUST read [WRITING.md](WRITING.md) before it writes or changes a comment or a docstring. It says who
  reads them, and what helps that reader.
- A standard algorithm, which is one that has a name in books, such as a flood fill, MUST have exactly one implementation
  in Rust and exactly one description. The description goes into `docs/algorithms.md`, which whoever needs it first
  creates. Code links to it with an anchor, in both languages. The sim engine in Python keeps implementations of its
  own, because a witness that borrows them could not disagree. Some algorithms are in Rust twice today. They wait for a
  card of their own. Until then, call one of them if it fits, and otherwise ask the architect. You MUST NOT add another
  copy.
- The game in Unreal Engine 5 is the only UI subsystem. The web page and its server in Python are gone, and MUST NOT come back. Whatever we miss
  without them MUST be built in Unreal.
- A PDF made for Terry MUST be committed and pushed, in `docs/posters`. Its name has the time in UTC
  when it was made, as in `xpired-posters_2026-12-23_2021Z.pdf`. Its pages have only the day, in
  US/Eastern, as in `2026-12-23`. A new version takes the place of the old one, which stays in the
  history. The posters are a snapshot, and nobody promises that they are right in every detail. They are brought up
  to date in [the big pass](#after-every-sprint), and SHOULD NOT be updated in between.
- When Terry writes "XCOM" or "XC", he means either Firaxis game. Where they disagree,
  XCOM 2 wins, for now.
- Numbers from the XCOM games are a good starting point for balance. Names,
  wording, art, maps and story MUST be our own, and text MUST NOT be copied from
  the games or their wikis. Their settings files MAY be read for numbers. Their
  art, models and maps MUST NOT be opened, even for ideas. Ideas come from
  playing the games and from photos of real places.
- Claude MAY run up to 8 subagents at a time, one level deep. When more of them or
  another level would help, Claude SHOULD ask Terry for it.
- Claude chooses the model and effort for a subagent by the work: Opus/medium for
  drawing places and similar work, and Sonnet for simple chores. A subagent SHOULD NOT
  inherit a higher effort from the session that starts it.
- Tools SHOULD be the newest stable release: uv, ruff, pyright, Python 3.15.x,
  Rust, the Microsoft C++ compiler and the rest. Update them before starting work that needs them.
- Our C++ MUST be C++20, which is the newest finished standard that Unreal Engine 5.9 allows. For the game in Unreal, the Microsoft compiler
  SHOULD be the newest that Epic supports for our version of Unreal, which can be older than the newest stable one. When a new version of Unreal
  allows a newer finished standard, move to that.
- The game in Unreal is made for Terry's workstation, with a Ryzen 7 9800X3D and a GeForce RTX 5070 Ti. There, it MUST draw at least 60 pictures
  per second natively at 3840 x 2160, which means without DLSS and without generated pictures. It SHOULD reach 100 or more, and DLSS and frame
  generation MAY help with that. Nobody has measured it there yet, and #0175 has what Terry said about it. The laptop is only for the time until then.
- The version of Rust is pinned in [rust-toolchain.toml](rust-toolchain.toml), as Python's is in
  `.python-version`. Moving to a new version MUST be a commit of its own. Before it is merged,
  `check.py`, `tests/check_fingerprints.py --python` and `tests/compare_fights.py --long` MUST pass.
- A story of a sprint is named `SprintNN-Tnn-Smm`, as in `Sprint01-T02-S03`: turn 2, story 3. Every story goes into the first
  turn that its blockers allow, and all stories of a turn are worked on side by side.
- A story of the cleanup is named `E_PSC040-Tnn-Smm`, as in `E_PSC040-T01-S03`, so that everybody sees which epic owns it. It waits in Ready For Work
  until the cleanup begins.
- **A turn of a sprint is everything that is worked on at the same time.** So two stories that are In Progress at once MUST be of the same turn, whichever
  computer or agent works on them. The next turn begins when every story of this one is in Ready For Review, or in a lane in which it waits. When
  somebody begins a story of a later turn while this one still runs, that story becomes a part of this turn. Whoever begins it renames its card
  at once, and corrects the table on the card of the sprint. (In a battle, a turn is something else.)
- Every sprint ends with the same [ceremonies](#after-every-sprint). The architect makes a card for each.

## Names

- **Words in [the glossary](docs/glossary.md) matter.** Code, documents, cards and conversation MUST use them for the
  things that it describes, and MUST NOT use another word for one of those. Whoever sees one misused, even slightly,
  MUST say so at once, whoever it was. Whoever needs a new term of ours MUST put it into the glossary first. The
  ordinary meaning of a word stays allowed: a page can have a link, and a wall has two sides.
- Three names in the code are older than their term: `side` for a team, `reaction` for a shot on overwatch, and
  `Structure` for a building. They are in saves too, so they change together with a `FORMAT`, on cards of their own. You
  MUST NOT rename them in passing, and do not have to report them. New names MUST use the term, apart from a field in
  JSON that every neighbor calls `side`.
- The word "engine" MUST NOT stand alone, because most people in games think of Unreal or Unity then.
  Ours is the **sim engine**: it decides what happened.
- What shows a battle and takes the clicks is the **UI subsystem**, which is our game in
  Unreal Engine 5. It is told what happened and can be swapped. It MUST NOT be called an engine, apart
  from the name of the product.
- **`SimMediator`** is the part between the sim engine and everybody who wants something from it: a UI
  subsystem, bots or tests. It also runs the turns and looks after saves and logs. For people who know
  design patterns, it is a Mediator.
- Say "versioned set of rules", and not "rule numbers".
- The hash is written `SHA2-256` and never without the 2, because SHA3-256 is a different one.

## Keeper and architect

- The keeper is the session on Terry's laptop that holds the lease for the
  architect's host. It exists to protect the architect: it MUST NOT archive or
  delete the architect's session. The agentspace host MAY come and go.

## Rules for the sim engines

- A sim engine MUST NOT depend on a UI subsystem or know how a battle is drawn.
- A battle MUST have exactly one seed, and that is its only source of randomness. The same setup and orders MUST
  produce the same events, bit for bit, on Linux/arm64, Linux/amd64 and Windows/amd64, with the pinned version of
  Rust and the newest stable Python. There are no exceptions.
- Rules MUST use whole numbers. Another language has to be able to reproduce
  every result exactly.
- **Rust gets everything first, and Python follows.** The sim engine in Python MUST stay up to date, as a witness for
  the one in Rust. Both MUST produce the same events from the same setup and orders. A change to the rules MUST reach
  both in the same commit, and `check.py` MUST fail when they disagree
  ([ADR0003](docs/adr/0003-python-engine-as-witness.md)).
- The sim engine in Python MUST change only when its contract as a witness requires it: when [the rules](docs/rules.md)
  have changed, when something else that the comparison covers has changed in Rust, which today includes bots and the
  map generator, or when Python gives another result than it should. You MUST NOT try out a rule there first, or make
  it simpler or faster for its own sake. Comments, and what a linter or a new version of Python demands, are no
  change of what it does, and MAY change.
- ADR0003 needs to know whether the witness still finds anything. So whoever changes a rule, a fix included, MUST report
  what the comparison found once both languages had the rule, and `cargo test` had missed, or "nothing". The architect
  writes that on the card, with the number of such cards in a row that found nothing, this one included.
- The sim engine in Rust is authoritative, and the one that customers get. Written tests of the rules MUST be in Rust.
- When the two sim engines disagree and nobody expected it, neither is right by default. All other work on them MUST
  stop until the root cause is known and both agree again, as
  [ADR0003](docs/adr/0003-python-engine-as-witness.md#when-they-disagree) says.
- A bot MUST use only what its team knows.
- In the game, the seed MUST be in two places only: in the sim engine, and in the save. It MUST NOT be in an event that a
  team is told, in the log of a battle, in the text of an error or in what a player sees after a battle.
  Tests and programs for developers MAY name a seed, because that is how they repeat a battle.
- What a person is sent MUST hold only what their team has learned. The events come from `Outcome::learned`,
  which is `Battle.known` in Python.
- A bot MUST NOT remember anything between orders. Whatever it needs belongs in
  the battle, so that a loaded battle continues exactly as it would have.
- Loading, starting or restarting a battle MUST take less than half a second,
  even for the longest battle the rules allow. `tests/test_rust_saves.py` enforces it for Rust, and
  there is no limit for Python, because no player waits for it. The limit also applies to the 3D graphics.
- Before trying to make a sim engine faster, an agent MUST read [docs/speed.md](docs/speed.md). It lists
  what is worth another look, and what was tried and led nowhere. Whoever rewrites a large part of
  the code that an entry names MUST check whether the entry still holds.
- After changing a place, a theme, a squad, a weapon, `RULES` or what a letter means, run
  `uv run xpired data`. The sim engine in Rust reads all of these from the file that it writes.
- When a change means that old recordings can no longer be read, or no longer
  replay the same, `FORMAT` MUST be raised in `events.py` and in
  `engine/src/recordings.rs`.
- The save files of the `SimMediator` have a number of their own, `FORMAT` in
  `engine/mediator/src/save_file.rs`. It MUST go up when the layout of a save, an event or the logic of
  a rule changes, a fix included.
- After raising a `FORMAT`, run `uv run python tests/write_saved_battles.py`. It writes the saved battles in
  `engine/tests/recordings` and `engine/mediator/tests/saves` again, which notice a rule that changed without a
  new `FORMAT`.
- From version 1.0 on, a new version MUST open every battle saved by version 1.0 or later
  and continue it under the rules it started with. Before that, any change MAY break old
  saves ([ADR0006](docs/adr/0006-old-saves-keep-working.md)).
- A new place for the map generator goes in a file in `src/xpired/places` and in a theme, which is in the same
  folder or in `src/xpired/themes.py`. `tests/test_places.py` checks every drawing.
- Rules MUST read a weapon's numbers and MUST NOT check its name.
- What a rule needs MUST come from the set of rules that the battle saves, described in
  `src/xpired/rules.py`, or from what its map and units say. Its `version` MUST go up when anything
  about the balance changes, weapons and obstacles included. `tests/test_rules.py` enforces it.

## How work gets done

The architect plans, reviews and merges, and other agents build.

1. Give each card its own worktree and branch, and an agent at Opus/medium. Two agents SHOULD NOT change the same
   part of a sim engine at the same time.
2. Give the agent the card, what the card leaves open, the files that matter, and the rules below.
3. When it reports, read every changed line yourself. A report says what an agent believes, and the code says
   what is true.
4. Merge `main` into the branch, run `uv run check.py` there, and look at the change in the game when it can be
   seen, or at pictures of it from Windows. Try something the agent did not try.
5. Merge into `main` with `--no-ff`, check the language of the changes, and push.
6. Move the card to Ready For Review, and write on it what the next reader needs to know. Only Terry moves a
   card to Completed.

- To see whether a test notices mistakes, make some on purpose in a copy. Each one MUST still compile and MUST
  change what the code does, and an unchanged copy has to pass.
- A change to the rules or to bots also needs `tests/compare_battles.py`, before and after. No battle may end
  without a winner, and soldiers should win between half and two thirds of them.
- A change that is only about speed or structure MUST NOT change a single battle. One that is meant to make
  something faster SHOULD be measured before and after with `tests/compare_speed.py`, on the same computer
  with nothing else running.

### After every sprint

The Post Sprint Ceremonies (PSC) begin when everything is built, and the next Sprint Planning waits for them.

1. **The demo.** Terry plays what the sprint has built, and says what works and what does not. During the sprint, no story waits for
   that. Whatever only playing can answer goes onto the card of the demo, with how to try it, and work goes on.
2. **Look alone.** The architect and Mara, our L7, read the new code, and neither hears first what the other found. Only then does
   an agent who did not write it hunt for weak tests, with mistakes on purpose. What the two found says where to look first, and after
   that come the places where nothing else checks us.
3. **Measure the speed.** One agent measures the sim engine with the `SimMediator`, and another one the UI subsystem. Each compares the
   version from before the sprint with today's, on the same computer, and makes a profile of where the time goes. So nobody notices late
   that something got slower.
4. **One meeting with Terry.** It begins with a walk through what was built, and Terry's questions. Then come the findings, and each is
   for now, for Backlog or for never. Last comes a look back: what went wrong in how we worked, and which rule changes?
5. **One cleanup, of two turns at most.** Its card is the epic for the debt that any of these ceremonies finds, and each piece is a story
   under it. Its list is closed, and the rest goes to Backlog. After it, an agent looks for a newer release
   of everything in `vendored`, and takes it or says why not. The documents come last, and somebody new to them tries every step. At the very
   end, all checks MUST pass on Linux/arm64, Linux/amd64 and Windows/amd64.
6. **Groom the Backlog.** An agent reads every card in it: is it still true, is it still wanted, and does it wait for the right card?
   The architect corrects the cards. What is done or OBE gets archived when Terry has said yes, and its first line says what overtook it.

A sprint has two parts: first all stories, and then all PSCs. A PSC itself has no turn and no story number. The title of its card begins with
a number of its own instead, as in `PSC010: Read the new code, each alone`. The numbers go up by ten, like lines in BASIC, so that a
new step fits in between, and each PSC waits for the one before: PSC005 is the demo, PSC010 is reading alone, PSC020 the hunt, PSC022 the
speed of the sim engine, PSC024 that of the UI subsystem, PSC030 the meeting, PSC040 the cleanup, PSC045 what is vendored, PSC050 the documents
with the checks on every platform, and PSC060 the Backlog.
One card on the board keeps track of all of them, which is #0174. Whoever adds, renames, moves or archives a PSC MUST correct that card in
the same piece of work.

About every third sprint, a big pass comes on top: all comments, all documents, the posters, and a full paydown of tech debt.

*Why in this order: in the first round, we wrote the documents before the last changes to the code, and wrote many of them again on the
same day. We hunted for weak tests twice, too.*

### What every agent is told

- Stay in your worktree. Commit in small steps to your own branch, and do not push, merge or rebase unless you
  are asked to.
- Do not use `git stash`. All worktrees share one list of stashes, so one agent can get the changes of another.
  Commit unfinished work to your branch instead.
- Write a test for every rule, and see it fail before the rule exists. Do not weaken a test to make it pass. If a
  rule changed on purpose, say which tests had to change and why.
- For every promise that a new or changed test makes, put in a mistake that would break it, and see the test fail.
- Comments, names and documents about your change are a part of it, and no ceremony does them for you later.
- Prefer the simplest code that does the job, and delete what your change makes unnecessary.
- A change to the map format or to the events is as small as it can be, and the report explains it.
- Do not start other agents, touch the board, or stop programs that you did not start.
- Report what you built, what you decided where the card was silent, what could clash with other work, what you
  measured, and what does not work. Say it plainly.

### Clean room

- An agent that reads the code or the tests of another game MUST NOT write ours. It describes a situation in
  plain words, and an agent that has seen only that description writes the test.
- Maps come from photos and descriptions of real places, and real bases are never copied. Images from map
  services MUST NOT be traced.
