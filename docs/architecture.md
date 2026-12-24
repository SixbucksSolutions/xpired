# How Xpired is built

This is for whoever wants to change the code. Everybody here calls the `SimMediator` "she".

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## The idea

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/who-is-who-dark.svg">
  <img alt="The screen and the bots send orders to the SimMediator, which passes them on to the sim engine. The sim engine decides what happens. The SimMediator tells each side only what it learned." src="pictures/who-is-who-light.svg">
</picture>

The sim engine decides what happens, and does not know how a battle looks. The screen shows what happened, and
knows no rules. So 3D graphics can take the place of the browser page without touching a rule. The `SimMediator`
stands between them, and makes sure that nobody learns more than their side has seen.

Every battle grows from one number, its seed. The same seed and the same orders always give the same battle, on
every computer. So the start and the orders are enough to bring back a whole battle.

**There are two sim engines, and they check each other.** The browser game uses the one in Python for now. The one
in Rust is [about 16 times as fast](speed.md), and will take over later. Every test run plays the same battles on
both, and the smallest difference counts as an error
([ADR0003](adr/0003-python-engine-as-witness.md)).

## Who is who

| Part | In Rust | In Python | What it does |
| --- | --- | --- | --- |
| Sim engine | [`engine`](../engine) | [`battle.py`](../src/xpired/battle.py) and what it uses | Decides what happened. It opens no files, reads no clock and does not know how a battle is drawn. |
| `SimMediator` | [`engine/mediator`](../engine/mediator) | [`games.py`](../src/xpired/games.py) does her work | Runs the turns, saves, loads and, in Rust, writes logs. |
| Adapter | Comes with #74 | [`server.py`](../src/xpired/server.py) | Turns what a UI subsystem speaks, such as HTTP and JSON, into calls. |
| UI subsystem | [`viewer`](../viewer), in the browser | The same | Shows a battle and takes the clicks. |

**The browser game still runs on Python.** Moving it to Rust is #74 on the board. In Rust, `battles` is a small
program that plays, lists and checks battles without a UI:

```bash
cargo run --release --manifest-path engine/Cargo.toml -p xpired-mediator --bin battles
```

In the terms of design patterns, the `SimMediator` is a Mediator, `Battle` is a Facade, and an order is a
Command. The sim engine is the Functional Core, and everything around it the Imperative Shell.

## What happens on every order

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/one-order-dark.svg">
  <img alt="An order goes from the UI subsystem to the SimMediator and on to the sim engine, which checks it, carries it out and returns everything that happened. The SimMediator lets the bots play, saves the battle, and answers with what the person's team learned and can do now." src="pictures/one-order-light.svg">
</picture>

- An order that is not allowed changes nothing, and the answer says why.
- `Battle::submit` returns two things: all events, and what each team learned. The second one cannot be made
  from the first later, because it depends on what the team saw at that moment.
- A UI gets only plain data about its own team. All events would give away where hidden enemies are.
- A bot chooses from a `TeamView`, which has only what its team knows. A bot that peeks does not compile.
- If the sim engine panics, the `SimMediator` throws the battle away, because it may be half changed. The save
  is still there.

## What is inside a battle

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/inside-a-battle-dark.svg">
  <img alt="A battle holds its BattleSetup, the orders so far and its BattleState. The state has the random numbers, the turn and the Battlefield, which is the TerrainGrid and the teams." src="pictures/inside-a-battle-light.svg">
</picture>

These are the names in Rust. Some choices look more complicated than they have to be. Each has a reason:

- **A battle keeps no events.** The setup and the orders give every one of them again.
- **The `TerrainGrid` does not say who stands on a tile.** Bots get the whole grid, and would see hidden
  enemies. The `Battlefield` answers that.
- **Only the `Battlefield` moves or places units.** So a living unit is always on exactly one tile.
- **A unit knows only the team it started on, a falling building names the team it waits for, and nothing asks
  for "the other team".** That leaves room for more than two teams, and for units that change teams.
- **Whether a battle is over is worked out and not stored.** So the two can never disagree.
- **What happens to several units goes by their IDs, across all teams.** Going through one team after the other
  looks right in ordinary battles and is wrong. Only what the teams see is worked out for one after the other.

## What a save holds

A save has the start of a battle and every order since. Loading plays the orders again. So going back to an
earlier order needs no second save.

It is a text file with one JSON object on each line:

```text
{"format":16}
{"label":{"battle_id":"...","turn":4,"is_over":false,"winner":null,"saved_at":...}}
{"battle_setup":{"seed":"3","max_turns":20,"rules":{...},"map":{...},"units":[...]}}
{"order":{"type":"overwatch","unit":2}}
{"replay_checksum":{"algo":"sha2-256","value":"..."}}
{"file_checksum":{"algo":"sha2-256","value":"..."}}
```

Loading asks five questions, in this order:

1. **Is the file intact?** `file_checksum` is the SHA2-256 of every byte in the lines above it.
2. **Can this sim engine open it?** The format decides.
3. **Does the setup make sense?**
4. **Is every order allowed?**
5. **Did it come out the same?** `replay_checksum` is the SHA2-256 of all events, which are not in the file. If
   it is wrong, the file is fine and the rules have changed.

The list of saves reads only the first two lines. A rule MUST NOT depend on the label.

Beside each save is a log. It also has what a replay cannot tell: which build it was, why a bot gave an order,
what was refused, and every crash. No battle needs its log to load.

The browser game has an older kind of save, which is a recording with every event. Its format has a number of its
own. [ADR0006](adr/0006-old-saves-keep-working.md) says what we promise about old saves.

## How it is tested

For every test, ask which mistake it would find that nothing else finds. One that finds none goes.

| Which mistake | What notices it |
| --- | --- |
| A rule is broken | The written tests in [`engine/tests/rules`](../engine/tests/rules), one file for each part of [the rules](rules.md). `cargo test` has to notice it alone. |
| A rule changes, and saved battles break | Small [saved battles](../engine/tests/recordings) with everything that is rare. Both sim engines and the `SimMediator` have to play them exactly as they did. |
| The two sim engines differ | `compare_fights.py`, `compare_engines.py` and `compare_maps.py` in [`tests`](../tests) |
| Both see something that the rules do not allow | [`slow_sight.py`](../tests/slow_sight.py), a third program for sight alone |
| Another computer gives other battles | [`check_fingerprints.py`](../tests/check_fingerprints.py), and [`clippy.toml`](../engine/clippy.toml), which forbids whatever is not the same everywhere |
| Somebody learns what their team does not know | `secrets.rs`, `knowledge.rs` and `views.rs` among the written tests, and `test_games.py` and `test_server.py` for the browser |
| The browser shows something that is not true | `test_viewer.py`, and [`viewer/tests`](../viewer/tests) |
| A place is drawn wrong | `test_places.py` |
| A link in a document, or a pointer in a comment, leads to something that is gone | `test_links.py` |

Python has written tests only for what Rust does not have, such as the browser's games and the drawings of places.

Nothing notices when both sim engines lay out land in the same odd way, when a bot chooses worse than it could, or
when a color or a position in the browser is off. None of these is a rule.

## More

- [rules.md](rules.md): the rules of a battle. They decide which sim engine is right.
- [adr](adr): the big decisions, and what we did not choose.
- [speed.md](speed.md): how fast it is, and what is worth trying.
- [posters](posters): every field of a save and every type, to print on paper.
- [pictures.py](pictures/pictures.py) draws the pictures here.
