# Xpired agent instructions

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

Read the [README](README.md) for the plan and the design. Decisions are
recorded in [docs/adr](docs/adr).

## This repository is public

It is part of Terry's professional portfolio. Conversation can be as salty as
Terry likes, but swearing and crude jokes MUST NOT reach a file, a commit
message, a pull request or a board card. Read the staged changes for language
before every push.

The game is called **Xpired**: part "inspired", part "expired". The local
folder keeps its older name, `XSpired`.

## Work

- Work is tracked on the **Xpired** localswim board. New cards go in Backlog with
  a priority from P0 to P5. Link a card to the ones it holds up with `blocks`.
- Cards MUST be worked in the board's triage order, which `localswim card
  triage-order` prints. A card moves to In Progress when someone starts it, and
  to Ready For Review when Terry can try it.
- A card that needs another host than usual says so in its first line, with a tag. Before starting any
  card, an agent MUST compare that with the host (`nproc`). If the host is too small, it MUST ask
  Terry before it starts. Whoever writes a card SHOULD add the tag when the work needs it.

  Work in which code is reviewed or written MUST have a medium host or a larger one. When it is not
  clear which size is right, an agent MUST ask for the larger one, because time is worth much more to
  Terry than what the host costs.

  | Tag | Agentspace host | Processors | Memory | For |
  | --- | --- | --- | --- | --- |
  | `#agentspacexs` | XS, c9g.large | 2 | 4 GB | Terry and the architect, only to talk |
  | `#agentspacesmall` | Small, m9g.large | 2 | 8 GB | Terry and the architect, to plan or to write documents |
  | None | Medium, m9g.xlarge | 4 | 16 GB | Most work on code |
  | `#agentspacelarge` | Large, m9g.2xlarge | 8 | 32 GB | Several agents who build and test |
  | `#agentspacexlarge` | XL, m9g.4xlarge | 16 | 64 GB | Long runs of many battles |

- `uv run check.py` runs every linter, type checker and test. It MUST pass before
  a push. [ADR0001](docs/adr/0001-strict-sane-linting.md) sets how strict the
  tools are.
- `./play.ps1` serves a finished build of the viewer, so that work in progress
  never changes a game somebody is playing. Use `npm run dev` in `viewer` to see
  changes as you make them.
- A PDF made for Terry MUST be committed and pushed, in `docs/posters`. Its name has the time in UTC
  when it was made, as in `xpired-posters_2026-12-23_2021Z.pdf`. Its pages have only the day, in
  US/Eastern, as in `2026-12-23`. A new version takes the place of the old one, which stays in the
  history.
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
  TypeScript 7.x, Rust, the Microsoft C++ compiler and the rest. Update them
  before starting work that needs them. `typescript-eslint` does not support TypeScript 7
  yet, so the viewer uses Oxlint with `oxlint-tsgolint`, plus Prettier.

## Names

- The word "engine" MUST NOT stand alone, because most people in games think of Unreal or Unity then.
  Ours is the **sim engine**: it decides what happened.
- What shows a battle and takes the clicks is the **UI subsystem**, such as the browser viewer or
  Unreal Engine 5. It is told what happened and can be swapped. It MUST NOT be called an engine, apart
  from the name of the product.
- **`SimMediator`** is the part between the sim engine and everybody who wants something from it: a UI
  subsystem, bots or tests. It also runs the turns and looks after saves and logs. For people who know
  design patterns, it is a Mediator.
- Texts from before these rules, this file included, change with #76.
- The hash is written `SHA2-256` and never without the 2, because SHA3-256 is a different one.

## Keeper and architect

- The keeper is the session on Terry's laptop that holds the lease for the
  architect's host. It exists to protect the architect: it MUST NOT archive or
  delete the architect's session. The agentspace host MAY come and go.

## Engine rules

- The engine MUST NOT depend on the viewer or know how a battle is drawn.
- A battle MUST have exactly one seed. The same setup and orders MUST produce
  the same events.
- Rules MUST use whole numbers. Another language has to be able to reproduce
  every result exactly.
- The Python engine MUST stay up to date after the faster wave 2 engine arrives, as
  a witness. Both engines MUST produce the same events from the same setup and
  orders. A change to the rules MUST reach both in the same commit, and
  `check.py` MUST fail when they disagree
  ([ADR0003](docs/adr/0003-python-engine-as-witness.md)).
- A computer-controlled squad MUST use only what its own side knows.
- What a person is sent MUST come from `Battle.known`, which holds only what
  their side has learned.
- A bot MUST NOT remember anything between orders. Whatever it needs belongs in
  the battle, so that a loaded battle continues exactly as it would have.
- Loading, starting or restarting a battle MUST take less than half a second,
  even for the longest battle the rules allow. `tests/test_games.py` enforces it.
  The limit also applies to the wave 2 engine and the wave 3 graphics.
- Before trying to make an engine faster, an agent MUST read [docs/speed.md](docs/speed.md). It lists
  what is worth another look, and what was tried and led nowhere. Whoever rewrites a large part of
  the code that an entry names MUST check whether the entry still holds.
- After changing `map_data.py`, `rules.py`, `events.py` or `games.py` in `src/xpired`, run
  `uv run xpired types`.
- After changing a place, a theme, a squad, a weapon, `RULES` or what a letter means, run
  `uv run xpired data`. The Rust engine reads all of these from the file that it writes.
- When a change means that old recordings can no longer be read, or no longer
  replay the same, `FORMAT` MUST be raised in `events.py`, in `viewer/src/recording.ts` and in
  `engine/src/recordings.rs`. Then save `viewer/tests/battle.jsonl` again.
- The save files of the `SimMediator` have a number of their own, `FORMAT` in
  `engine/mediator/src/save_file.rs`. It MUST go up when the layout of a save, an event or the logic of
  a rule changes, a fix included.
- From version 1.0 on, a new version MUST open every battle saved by version 1.0 or later
  and continue it under the rules it started with. Before that, any change MAY break old
  saves ([ADR0006](docs/adr/0006-old-saves-keep-working.md)).
- A new place for the map generator goes in a file in `src/xpired/places` and in a
  theme in `src/xpired/themes.py`. `tests/test_places.py` checks every drawing.
- Rules MUST read a weapon's numbers and MUST NOT check its name.
- What a rule needs MUST come from the set of rules that the battle saves, described in
  `src/xpired/rules.py`, or from what its map and units say. Its `version` MUST go up when anything
  about the balance changes, weapons and obstacles included. `tests/test_rules.py` enforces it.
