# Make Xpired your own

This is for everybody who wants to change Xpired, or to build something else on it. You need to know some Python
or some Rust. If you only want to play, [How to play](playing.md) is the page for you.

## What the license asks of you

Almost nothing. Under the [MIT License](../LICENSE) you may use, change, copy and sell all of this, also in a game
that is not open source. If you hand out a copy or a large part of it, the text of our license has to go with it.

Two things are not ours to give:

- **The libraries** have licenses of their own. [This table](adr/0007-rust-for-the-wave-2-engine.md#crates) has those
  of the Rust ones. All of them allow use in a game that you sell, and most want their text to go along too.
- **The names of others,** such as XCOM and Unreal, are their trademarks. [NOTICE.md](../NOTICE.md) says whose.

## Where to begin

| You want to | Begin with |
| --- | --- |
| Change weapons, squads or places, or try a rule | The Python part, in [`src/xpired`](../src/xpired). One command gives your numbers and maps to the Rust part, and with them to the game. |
| Build a game of your own on our rules | The Rust part, in [`engine`](../engine). It is faster, and made to go into other programs. |
| Make the game look different | Our game in Unreal Engine 5, in [`unreal`](../unreal). It is in C++, and knows no rules, so you cannot break one. [This](architecture.md#the-game-in-unreal-engine-5) is how it is built. |

**The rules exist twice,** in Python and in Rust, and every test run compares the two. That finds many mistakes, and
it means that a new rule has to be written twice. [You can leave one behind](#leave-behind-what-you-do-not-need).

What works today, and what does not:

- You can play single battles against bots in Unreal Engine 5, on Windows, in simple shapes. You have to build the game yourself. It runs on the Rust part.
- The Rust part has the rules, the maps and the bots, and saves battles. Programs in Rust and in C++ can use it, also on Linux.
- The Python part has the same rules, maps and bots, to check the ones in Rust. There is no game on it.
- There is no online play.
- Until version 1.0, saves can stop working with any update.

## Set it up

You need [uv](https://docs.astral.sh/uv/) and [Rust](https://rustup.rs/), on Windows or Linux. The tests also build a small program in C++. For that, you need `g++` on Linux, and the
[Build Tools for Visual Studio](https://visualstudio.microsoft.com/downloads/) with "Desktop development with C++" on
Windows, which Rust asks for there anyway. uv gets everything that checks the C++ by itself. In the folder of your fork, this runs every check and every test:

```bash
uv run check.py
```

It ends with "Every check passed." If it does not, before you have changed anything, then something is missing on
your computer, and the text above says what. A warning of a compiler counts as an error here. In Rust, you can
turn that off for one command with `CARGO_BUILD_WARNINGS=warn` in front of it. [The README](../README.md#play) says what else
the game takes, and how to build and start it.

These work without the game, and without Unreal:

| Command | What it does |
| --- | --- |
| `uv run xpired battle --seed 7` | Lets the computer play both teams of a battle, and saves a recording |
| `uv run xpired verify FILE` | Plays a recording again and compares every event |
| `uv run xpired batch --count 200` | Lets the computer play many battles, and says who won |

## Change a weapon

1. Change a number in [`weapons.py`](../src/xpired/weapons.py), such as `damage_high` of the rifle.
   [`events.py`](../src/xpired/events.py) says what each number means, under `Weapon`.
2. Give the change to the Rust part too:

   ```bash
   uv run xpired data
   ```

3. On Windows, with Unreal: build the game again and try it, as [the README](../README.md#play) says.
4. See whether battles are still fair. We like it when soldiers win between half and two thirds of them.

   ```bash
   uv run xpired batch --count 200
   ```

5. Run `uv run check.py`. **Two checks fail now, and that is right.** They are there to notice when the balance
   changes and nobody meant it. Each says what to do: raise the `version` in `rules.py`, and write the new numbers
   into `tests/test_rules.py` and `tests/check_fingerprints.py`.

Squads are in [`scenario.py`](../src/xpired/scenario.py), and the numbers of the rules in
[`rules.py`](../src/xpired/rules.py). They work in the same way.

## Add a place

A place is a small drawing made of letters. [`place.py`](../src/xpired/places/place.py) explains how to draw one, and
[`farm.py`](../src/xpired/places/farm.py) has examples. This one is a shed with a window, a table and a door:

```python
TOOL_SHED = draw(
    "Tool shed",
    """
  +-+w+-+
 .|d    |
  +     +
 .|     (
  +-+w+-+
""",
    roof=True,
    steep=True,
)
```

1. Put it at the end of `farm.py`, and add `farm.TOOL_SHED` to `others` of the farm in
   [`themes.py`](../src/xpired/themes.py). No map has a place that is not in a theme.
2. Look for mistakes in the drawing. Without `steep=True`, this one would have a flat roof that nobody can get to,
   and the test says so.

   ```bash
   uv run pytest tests/test_places.py
   ```

3. Run `uv run xpired data`, and then `uv run check.py`. It wants the new numbers in `tests/check_fingerprints.py`,
   because battles are on other maps now.

## Build a game on the Rust part

Your game can be a project of its own, and does not need a fork. This is all it takes to play a battle. In
`Cargo.toml`:

```toml
[dependencies]
xpired-mediator = { git = "https://github.com/SixbucksSolutions/xpired" }
xpired-engine = { git = "https://github.com/SixbucksSolutions/xpired" }
```

And in `src/main.rs`:

```rust
use xpired_engine::events::{Order, TeamId};
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::person_against_bot;
use xpired_mediator::problem::Problem;

fn main() -> Result<(), Problem> {
    let mut mediator = SimMediator::new("saves", "my-game 0.1.0");
    let battle = mediator.start_random(person_against_bot())?;
    let mut now = mediator.update(battle.battle_id, TeamId::Soldiers, 0)?;
    // A very bad player, who ends every turn and lets the aliens come.
    while !now.is_over {
        now = mediator.order(battle.battle_id, TeamId::Soldiers, Order::EndTurn {})?;
        println!("{} things happened", now.events.len());
    }
    mediator.close(battle.battle_id)
}
```

`now.events` is what your graphics show, and `now.choices` what the player can do next. The battle is saved after
every order. One battle is open at a time, so starting or loading another one closes the first. If it could not be
saved, that is refused until your player agrees, and the documentation shows how to ask. In a copy of this
repository, the next command opens the documentation of everything your game can call. It does not expect you to
know much Rust:

```bash
cargo doc --no-deps --workspace --open --manifest-path engine/Cargo.toml
```

Before version 1.0, names and saves can change at any time. So add `rev = "..."` with a commit to both lines in
`Cargo.toml`, and move on when you want to.

### In C++

A game in C++, such as one in Unreal Engine 5, uses the same rules through a library with four functions. It needs a copy
of this repository to build the library, and then no Rust any more:

```bash
cargo build --release --locked --manifest-path engine/Cargo.toml -p xpired-adapter
```

Your program sends a request as text in JSON, such as `{"saves":{}}`, and gets text in JSON back.
[`xpired_adapter.h`](../engine/adapter/include/xpired_adapter.h) explains everything, with an example for each request, and
[`game.cpp`](../engine/adapter/tests/cpp/game.cpp) is a small program that uses it.
[This](architecture.md#what-to-do-in-unreal) is what our own game in Unreal does to use it.

## Leave behind what you do not need

**Only Python.** You do not have to install Rust. But there is no game to play then, only battles between bots, because the game in Unreal
needs the Rust part. Leave the folder `engine` where it is, because some tests read files
in it. Then:

1. Delete `test_compare_fights.py`, `test_compare_speed.py` and `test_rust_saves.py` in `tests`.
2. In [`check.py`](../check.py), take out the checks whose names have "Rust" in them, and "Same battles on every
   computer".

**Only Rust.** Build on it as above, and leave this repository alone. The maps and squads come from Python, in
`engine/data/game.json`. So you need Python again when you want to change those.

**How we work.** [AGENTS.md](../AGENTS.md), [handoff.md](handoff.md) and the folder `L7-L8 Review` are for
the people and AI agents of this project. Nothing in the game needs them. If you work with an AI agent, change
`AGENTS.md` first, because the agent will follow it. Numbers such as #0074 are cards on our own board.

## Read on

- [Glossary](glossary.md): the words that mean something special here
- [How Xpired is built](architecture.md): the parts, a battle from the inside, and what a save holds
- [The rules](rules.md), exactly as both sim engines follow them
- [Decisions](adr), with the reasons and what we did not choose
- [Speed](speed.md): what we measured, and what did not help
- [How to write for Xpired](../WRITING.md): why there are comments where there are

## Talk to us

**Please [open an issue](https://github.com/SixbucksSolutions/xpired/issues/new). We mean it.** Questions are as welcome as
bugs and ideas, and so is a link to what you have built. If you got stuck on this page, that is a bug in this page, and
we want to know about it.
