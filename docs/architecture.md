# How Xpired is built

This is where to begin when you want to change the code. It shows the parts, and follows one shot from the click to the save.

Xpired is a turn-based game: four soldiers, whom the player commands, fight five aliens on a map made of tiles. If you have
not played it yet, [do that first](../README.md#play). One battle is enough, and then you know what all of this is about.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

**A few words come up everywhere,** and mean something special here: unit, team, order, event, setup, seed, sim engine, `SimMediator`,
bot, UI subsystem and Adapter. [The glossary](glossary.md#the-basics) explains them in three minutes. We call the `SimMediator` "she", so
"she saves the battle" means that part of the program. A number such as #0074 is a [card](glossary.md#card) on our board.

## The idea

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/who-is-who-dark.svg">
  <img alt="The screen and the bots send orders to the SimMediator, which passes them on to the sim engine. The sim engine decides what happens. The SimMediator tells each team only what it learned." src="pictures/who-is-who-light.svg">
</picture>

**The sim engine decides, and the screen shows.** The sim engine does not know how a battle looks. The screen shows what
happened, and knows no rules. So [Unreal Engine 5 can take the place of the browser page](#from-the-browser-page-to-unreal-engine-5),
and nobody has to touch a rule. The `SimMediator` stands between them, and makes sure that nobody learns more than their team has seen.

**The same setup and the same orders always give the same battle, on every computer.** A battle is played by a program that
only calculates: with the same orders, the seed 7 gives the same map, the same rolls and the same end on your laptop and on
everybody else's. Much of what looks strict here is there to protect this. The sim engine never reads the clock and
never depends on the order of a hash map, because both are different in every run. It uses only whole numbers, because
fractions such as 0.1 are rounded, and not always in the same way.

We get a lot for it:

- A save needs only the setup and the orders. To load it, we play the battle again.
- When a player reports a mistake, we can see it happen again.
- Two programs can check each other, and that is the next point.

**There are two sim engines.** The one in Rust is [about 16 times as fast](speed.md), and is the one that goes into
the finished game. The browser game uses the one in Python for now. Every test run plays the same battles on both, and the smallest
difference counts as a mistake. That finds a lot, because two programs written separately rarely go wrong in the same way
([ADR0003](adr/0003-python-engine-as-witness.md)).

## Who is who

| Part | In Rust | In Python | What it does |
| --- | --- | --- | --- |
| Sim engine | [`engine`](../engine) | [`battle.py`](../src/xpired/battle.py) and what it uses | Decides what happened. It opens no files, reads no clock and does not know how a battle is drawn. |
| `SimMediator` | [`engine/mediator`](../engine/mediator) | [`games.py`](../src/xpired/games.py) does her work | Runs the turns, saves, loads and, in Rust, writes logs. |
| Scene | [`engine/scene`](../engine/scene) | The page does it itself, in [`viewer/src`](../viewer/src) | Works out what there is to draw from the events that a team has learned, says each event in words, and says which order a click means. [More below](#what-there-is-to-draw). |
| Adapter | [`engine/adapter`](../engine/adapter), for programs in C++ | [`server.py`](../src/xpired/server.py), for the page in the browser | Takes a request in JSON, calls the right function of the `SimMediator`, or of `games.py`, and returns the answer in JSON. |

The page in the browser is in [`viewer`](../viewer), and is written in TypeScript. It talks to `server.py`.

**Where to look for a rule.** Most files have the same names in both languages, so you can compare them side by side:

| Question | In [`src/xpired`](../src/xpired) | In [`engine/src`](../engine/src) |
| --- | --- | --- |
| What happens on an order? | `battle.py` | `battle.rs`, and the folder `battle` |
| Where can a unit go? | `paths.py` | `paths.rs` |
| Who sees whom? | `sight.py` | `sight.rs` |
| What stands where, and what protects whom? | `grid.py` | `battle/terrain_grid.rs`, `cover.rs` |
| Does a shot hit? What does a grenade do? | `battle.py` | `shots.rs`, `explosions.rs` |
| What does a bot do? | `bots.py` | `bots.rs` |
| How is a map made? | `terrain.py`, and the folder `places` | `terrain.rs`, `land.rs` |

**The browser game still runs on Python.** In Rust, `battles` is a small program without a page. This lets two bots play a battle and
saves it:

```bash
cargo run --release --manifest-path engine/Cargo.toml -p xpired-mediator --bin battles play
```

### From the browser page to Unreal Engine 5

The page is the UI subsystem today, and Unreal Engine 5 will take its place. As soon as Unreal can do the
same, the page is deleted, together with its server in Python, and it MUST NOT come back. So the page MUST NOT get new features, only what it
needs to keep working. Until then, a small server in Rust MAY take the place of the one in Python, if the page itself does not change
(#0074).

**So far, one can play a whole battle in Unreal, in basic shapes: walk, shoot, throw grenades, go on overwatch, use a door, reload, bring a building down, and win or lose.** It is in
[`unreal`](../unreal), and uses the [Adapter](#how-a-program-in-c-calls-her). On Windows, with Rust, Unreal Engine 5.9, the Microsoft C++ compiler and the
.NET Framework SDK 4.8.1, one command builds the library and the game, and [checks the finished game](#how-the-game-in-unreal-is-checked):

```bash
uv run python unreal/build.py
```

When the game starts from a new folder for the first time, the firewall of Windows may ask whether it may accept connections. The game needs none, so
you can block them. The command does not wait for your answer, and passes with them blocked. Every development build of Unreal opens a port for a tool that measures speed, and there is no switch
for it. A Shipping build, which is the kind that players get, does not open one.

After that, this starts the game on the right half of the monitor on which the mouse is. It goes on with the last battle, or begins a new one when that is over:

```powershell
uv run python unreal/start.py
```

With `--show hut`, it begins with a building that one grenade brings down, and with `--show last-shot` right before a shot into a house.

At the bottom of the window is a button for everything that the player can do now, with its key, and below them are the keys of the camera. The code has three parts, and each can be changed without the others:

- [`BattleScene.cpp`](../unreal/Source/Xpired/BattleScene.cpp) draws. It puts each thing of a [scene](glossary.md#scene) in its place, takes it away, and
  remembers only what is on the screen. Which shape and color each kind of thing has is in [`Styles.cpp`](../unreal/Source/Xpired/Styles.cpp), and
  [`Shapes.cpp`](../unreal/Source/Xpired/Shapes.cpp) builds the shapes, with a dark line along every edge.
- [`BattleController.cpp`](../unreal/Source/Xpired/BattleController.cpp) takes the clicks and the keys, sends the orders, and shows the events one after the
  other. As long as some are left, nobody can give another order. It asks the library which order a click means, and where a soldier can walk, whom they
  can shoot and with which chance comes from there too. One table in it has every button, with its key and what it does.
  Before a grenade flies, it shows what the library says that it would do. When a building would come down with people of the team in it, it asks first.
- [`BattleCamera.cpp`](../unreal/Source/Xpired/BattleCamera.cpp) is the camera, with its own keys. It also goes by itself to where something happens, such as to
  somebody who shoots and their target, and hides the floors above them. It asks Unreal whether a wall is in the way, and then looks from
  another side. When the player moves it, they want to see something, so it stays there until their next order. Where something happens comes from the
  library. So when somebody shoots from the dark, the camera shows who is shot at and from where the shot comes, as far as the team knows.

[Colors of the 3D graphics](colors.md) says which color everything gets, and why. Nothing in the game has a light, so that each color is on the screen exactly
as it is there. The sides of a thing are a little darker than its top, which tells them apart.

Two things about it are not what you may expect from a project in Unreal:

- **The code places everything, and there is no level of our own.** A level is a file that is not text, so nobody can read in a review
  what has changed in it, and Git keeps every old version of it in full. `test_unreal.py` fails when a file that is not text, or a large
  one, gets into the folder.
- **Everything that comes from Epic stays out of this repository.** The [license of Unreal](https://www.unrealengine.com/eula/unrealengine) does not allow us to put
  Epic's code under ours. What the game needs from Unreal, such as the material of everything, it names by its path in the installed Unreal,
  and packaging copies it from there.

#### How the game in Unreal is checked

Before the build, [`tidy.py`](../unreal/tidy.py) lets clang-tidy look at our C++, which takes the headers of Unreal. `uv run python unreal/tidy.py` does only that.
What it does not look for there, and why, is in [`unreal/.clang-tidy`](../unreal/.clang-tidy).

No test in `check.py` sees what Unreal shows. So `unreal/build.py` lets a program play in the finished game after every build:

1. **The game writes down what really stands on its screen,** after every event: each shape with its place, size and color. It reads that from Unreal, and
   not from what it meant to draw.
2. **A program outside asks the same library for the scene at that moment.** It works out by itself where everything has to be, and
   [`compare.py`](../unreal/compare.py) compares the two. That goes over whole battles, with the turns of the bots.
3. **A click takes the same way as one with a mouse:** from a point in the window, through the camera, to a thing. [`player.py`](../unreal/player.py) plays a
   battle outside first and plans where to click, on slopes, upper floors and doors too. The game has to hit the same thing, and to get the same order from it.
   A click on a ladder has to go through it. Each battle goes on until it is over, and then another program opens the save and has to find the same battle.
4. **[`pictures.py`](../unreal/pictures.py) looks for good moments,** such as an alien beside a bush, and takes a picture of each, in two sizes. In the picture itself, it measures the
   [contrast](https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio) of everything that is in front with what is behind it: at least 7 to 1 for units, markers and texts,
   at least 3 to 1 for everything else that is in view, and at least 2 to 1 for what is out of view. The lines around a thing count too, and for an alien
   only they do. No text may lie on another one, or outside of the window.
5. **The camera follows a whole battle,** whose last shot is inside a house. After each order, the game asks Unreal what is between the camera and
   each unit, and the program outside works out whether they are in the picture and large enough.
6. **A hut comes down** after a grenade from a click, with people inside, on its roof and beside it. The warning, the question before the throw and
   who dies are compared with what the library says.
7. **Things that should never happen are tried too:** a missing file, a crash in the library, an answer that is no JSON, a save of another version, one that
   cannot be written, and a click when nobody of the team is alive. The player has to read what is wrong, and the game goes on whenever it can. Before
   something is lost, it asks.

Whether somebody understands a picture at a glance, no program can say. The pictures are in `unreal/Saved/screen`, so look at them after a change.

## What happens on every order

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/one-order-dark.svg">
  <img alt="An order goes from the UI subsystem to the SimMediator and on to the sim engine, which checks it, carries it out and returns everything that happened. The SimMediator lets the bots play, saves the battle, and answers with what the person's team learned and can do now." src="pictures/one-order-light.svg">
</picture>

This is how it is in Rust, and with Unreal. In the browser game, the same steps happen in Python today, and a
table below has both. The picture is about any order, and calls the soldier Vega.

Take a real shot, from the battle with the seed 38. The soldiers are the units 1 to 4, and the aliens 5 to 9. Unit 4 shoots at
unit 6, an alien 16 tiles away:

1. **The player clicks.** The UI subsystem sends the order `{"type":"shoot","unit":4,"target":6}` to the `SimMediator`.
2. **She passes it to the sim engine,** to a function called `Battle::submit`.
3. **The sim engine checks it.** If a shot were not allowed, nothing would change, and the answer would say why.
4. **It carries the order out and returns what happened,** as events:

   ```text
   shot_fired       Unit 4 at unit 6. The chance was 80, the roll was 36, so it is a hit, and a critical one
   unit_revealed    The aliens learn that the shot came into their view at (3, 6). Unit 4 is at (3, 2)
   unit_damaged     Unit 6 loses 6 and has 0 left
   unit_killed      Unit 6, by unit 4
   sight_changed    The aliens lose sight of two tiles that only unit 6 saw
   ```

5. **It also returns what each team learned,** which is less. No alien sees unit 4, not even the one that was shot. So they learn
   [where the shot came into their view](rules.md#a-shot-from-out-of-view), and neither who fired it nor from how far away. In all of their events, unit 4 is replaced by "unit 0", which stands for
   somebody they do not know:

   ```text
   For the soldiers:  shot_fired by unit 4, unit_damaged, unit_killed
   For the aliens:    shot_fired by unit 0, unit_revealed for unit 0, unit_damaged, unit_killed by unit 0, sight_changed
   ```

   This cannot be worked out later from the full list, because it depends on what a team saw at that very moment.
6. **She lets the bots play, if it is their turn now, and saves the battle.** After a shot it is still the player's turn, so she only
   saves.
7. **The player gets what their team learned,** and a list of what each unit can do now. The page draws that, and never has
   to know a rule.

To follow it in the code, begin here:

| Step | In Rust | In Python, as the browser game does it today |
| --- | --- | --- |
| 1 | No page yet (#0074) | `giveOrder` in [`viewer/src/engine.ts`](../viewer/src/engine.ts) sends it, and `do_POST` in `server.py` gets it |
| 2 | `SimMediator::order` in [`mediator.rs`](../engine/mediator/src/mediator.rs) | `Games.give` in `games.py` |
| 3 | `Battle::submit` in [`battle.rs`](../engine/src/battle.rs), and then [`checks.rs`](../engine/src/battle/checks.rs) | `Battle.submit` and `_check_shot` in `battle.py` |
| 4 | `fire` in [`actions.rs`](../engine/src/battle/actions.rs) | `_fire` in `battle.py` |
| 5 | [`senses.rs`](../engine/src/battle/senses.rs) | `_as_known_to` in `battle.py` |
| 6 | `let_bots_play` and `save` in [`open_battle.rs`](../engine/mediator/src/open_battle.rs) | `Games.give` in `games.py` |

Two things are built so that nobody can cheat, not even by accident:

- **A page gets only what its own team knows.** If it got everything, anybody who opens the tools of the browser could read
  where the hidden aliens are.
- **A bot chooses from a `TeamView`.** That is a type of its own, which has no field and no function for what the team does
  not know. It says from which tile somebody unseen fired, and not who that was. So in Rust, a bot that peeks does not even
  compile. In Python, only the comparison with Rust would notice.

**What if the sim engine has a mistake and panics?** Usually a panic ends the program. The `SimMediator` catches it, and
throws the battle away, because it may be half changed. The player is told, and can load the save from before that order. A panic in
her own code is not caught by her. In a program in C++, [the Adapter](#what-happens-after-a-panic) does that.

### One battle at most

**The `SimMediator` has one battle open, or none.** She could keep several, but then every part of the program would have to ask which
one is meant, and a wrong answer would show up as an order in the wrong battle. So she has a single slot, and only the battle in there
can take orders, let bots play, or write a save or a log. (This is about her. The type `Battle` of the sim engine has no limit, because
programs that compare battles need several.)

To load a save or to start a battle goes like this:

1. **She makes a [candidate](glossary.md#candidate).** For a save, that is where the [five questions](#what-a-save-holds) are asked. A
   candidate is a type of its own, and has no function for orders, bots or files. If something is wrong with it, it is gone. The open battle, its
   save and its log are as they were. Only the log of a save that could not be loaded gets a line about it.
2. **She checks that nobody loses anything.** The open battle is saved after every order. But if the last save did not work, because
   the disk is full, for example, she refuses, and the player has to agree first. The answer is a problem of the kind `unsaved`, and the call for
   "it is fine" is `close_without_saving`.
3. **The candidate takes the slot,** in one step, and the old battle is closed.
4. **Now the bots play,** until a person has to decide. When a bot crashes the new battle, no battle is open. The old one does not come back by
   itself, but its save has everything.

The calls about the open battle still want its ID. That is how a mistake of the caller gets noticed: a call with another ID is refused
and gets a line in the log of the open battle, and nothing else happens.

In the code, begin with `replace` in [`mediator.rs`](../engine/mediator/src/mediator.rs), and `Candidate` in
[`open_battle.rs`](../engine/mediator/src/open_battle.rs). The browser game still keeps several battles open, in `games.py`.

### How a program in C++ calls her

Unreal Engine 5 is written in C++, and she is written in Rust. Between the two is the Adapter, in [`engine/adapter`](../engine/adapter). It is a
library with four functions:

| Function | What it does |
| --- | --- |
| `xpired_new` | Makes a `SimMediator` for a folder with saves |
| `xpired_ask` | Passes a request on to her, and returns the answer. Both are text in JSON. |
| `xpired_free_text` | Takes an answer back when nobody needs it any more |
| `xpired_free` | Takes her back when the game ends |

**[`xpired_adapter.h`](../engine/adapter/include/xpired_adapter.h) is the whole manual for whoever writes the program.** It has every request with an
example, says who gives back what, and does not expect you to know Rust. A test sends every example, so none of them can be old.
[`game.cpp`](../engine/adapter/tests/cpp/game.cpp) is a small program that uses it.

**Why one function for everything, and not one for each request?** With one, every request can be wrong in the same few ways, and one place
checks for all of them. A new request changes no function, so an old program goes on working. And there are only four places where Rust has to
believe C++ without checking, which are the most dangerous lines that we have. The price is that the compiler of C++ cannot see a mistake in a
request. The answer says it instead, in `detail`.

**Several threads may call.** She does one thing at a time, so the Adapter has a lock around her, and a second call waits.

**No request has a seed,** and no answer. Whoever wants the same battle twice uses `start_again`, or `load` with `orders` 0.

#### What there is to draw

An event says what happened, and not what that looks like. When a building collapses, for example, its floors, walls and ladders go, there
is rubble, and markers disappear. If Unreal had to know that, only somebody with Unreal could test it. So a package of its own does it,
[`engine/scene`](../engine/scene). It turns what a team has learned into a [scene](glossary.md#scene), and Unreal puts each thing in its place. The Adapter
has three requests for it: `scene`, `changes` and `click`.

- **It is not in the sim engine,** which does not know how a battle is drawn, and the `SimMediator` does not know about it either.
- **It remembers nothing.** Each request goes through all events of the battle again, from the first one on. That sounds slow, and takes at most
  about 15 milliseconds in the longest battle. For that, nothing can be out of date after loading a save.
- **It compares the scene before and after each event,** and returns what differs. So nobody has to write down for each kind of event what it changes,
  and nobody can forget something there.
- **It says where each event happens,** in the field `where` of a change: from whom, and to whom. So a camera can go there, and Unreal does not have to
  know what each kind of event means. When the team does not see who did it, `where` tells no more than the event itself.
- **It gets only what the team has learned.** The two events that no team ever gets make it panic.

#### What happens after a panic

When a panic leaves a function that C++ has called, Rust ends the whole program. So the Adapter catches every panic that nobody has caught
before, which are those in its own code and in hers. The answer is a problem of the kind `crash`, and `detail` has the file, the line and the
functions that led there.

The open battle may be half changed then, and nobody may play on with it. So the Adapter throws her away, with the battle, and makes a new
`SimMediator` for the same folder. Nothing is saved on the way, so the last good save stays as it was, and the player can load it.

#### Why it is a DLL

A DLL is a library in a file of its own, which a program loads when it starts or later. On Linux, that is a `.so`. The other way would be a static library, which
becomes a part of the program while that is built.

| | DLL | Static library |
| --- | --- | --- |
| Several sim engines in one game, which [old saves will need](adr/0006-old-saves-keep-working.md#decision) | Each is a file of its own, and stays exactly as it was tested | They clash, because all of them have functions with the same names, and each brings its own copy of what comes with Rust |
| Building the game | Needs no Rust | Needs none either, but has to be built with the same settings for the C++ libraries of Microsoft |
| Where the lines for the log of a crash are | In a `.pdb` file of its own | In the one of the game |
| Shipping the game | **Two more files, which somebody has to list. If one is forgotten, the game works in the editor, and not for the player.** | Nothing to do |
| Trying a new version | **The editor has to be closed, because it holds the file** | The part of the game that uses it has to be linked again |

The first line decided it. With either of them, text has to go back to Rust to be freed, because Unreal has a memory manager of its own.

#### What to do in Unreal

[`Adapter.cpp`](../unreal/Source/Xpired/Adapter.cpp) does all of this, and `unreal/build.py` checks it after every build:

1. **Build the library on Windows, before the game.** The files are `xpired_adapter.dll` and `xpired_adapter.pdb`, in `engine/target/release`.

   ```bash
   cargo build --release --locked --manifest-path engine/Cargo.toml -p xpired-adapter
   ```

2. **List both files** under `RuntimeDependencies` in the [`Build.cs`](../unreal/Source/Xpired/Xpired.Build.cs) of the module, so that they get into the finished
   game. The files are outside of the project, so each entry says from where to where it is copied. Without the `.pdb`, everything works, but the
   log of a crash has no names and lines.
3. **Load the DLL by its path** with `FPlatformProcess::GetDllHandle`, and look up the four functions with `GetDllExport`. That is how a game can have several versions later.
   Linking with `xpired_adapter.dll.lib` is simpler, and works for only one.
4. **When a file is missing, say so and end the game.** Use `RequestExitWithStatus` with `Force`, because Unreal ends with the exit code 0 otherwise,
   whatever number you give it. A Shipping build writes no log, so only the exit code is left there.
5. **Close the editor before you put a new DLL there,** and start it again afterward.

After a panic, the log of the battle has names and lines of all functions that led there, those in C++ too. Unreal and Rust both find them with DbgHelp, a
part of Windows, and do not get in each other's way.

`FString::Replace` does not care about upper and lower case unless you tell it to. In a request, `BATTLE_ID` and `battle_id` are the same to it.

## What is inside a battle

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="pictures/inside-a-battle-dark.svg">
  <img alt="A battle holds its BattleSetup, the orders so far and its BattleState. The state has the random numbers, the turn and the Battlefield, which is the TerrainGrid and the teams." src="pictures/inside-a-battle-light.svg">
</picture>

These are the names in Rust. Some things are not done in the way that you would probably choose first. Here is why:

- **A battle keeps no list of its events.** You would expect one. But the setup and the orders give every event again, so it
  would only be a second copy that can be wrong.
- **The `TerrainGrid` does not say who stands on a tile.** A field for that on each tile would be handy. But bots get the whole
  grid, because everybody knows the map, and they would find the hidden enemies in it. So you ask the `Battlefield` instead.
- **Only the `Battlefield` can move a unit.** Then there is one place that makes sure that a living unit is always on exactly
  one tile, and never two units on the same.
- **Nothing asks for "the other team".** Today there are two, so that would work. We want to allow three teams later, and
  units that change to another team. For the same reason:
  - A unit knows only the team it started on. Which team it belongs to now is up to the `Battlefield`.
  - When a building is about to collapse, it stands until the other team has had a turn to get out. The building remembers
    the name of that team, and not "the other one".
- **Whether a battle is over is worked out whenever somebody asks,** from who is still alive and which turn it is. There is no field `is_over` in
  a battle, because it could say "no" when the last alien is dead already.
- **When something happens to several units, it goes by their IDs, across all teams.** Say that a grenade hurts two
  soldiers with the IDs 1 and 3, and two aliens with the IDs 2 and 5. Then the order is 1, 2, 3, 5. It is easy to write one loop
  over the soldiers and then one over the aliens, which gives 1, 3, 2, 5. In our battles, the soldiers always have the lowest IDs,
  so nobody would notice until somebody makes another kind of battle. [The rules](rules.md#everywhere) say which
  order is right. One thing goes team by team, what they see, because that belongs to a team and not to a unit.

## What a save holds

This is about the saves of the `SimMediator`, in Rust. The browser game has [an older kind](#the-saves-of-the-browser-game).

**A save is the start of a battle and every order since. Loading plays the orders again.** So a player can also go back to
an earlier order, without a save from back then: we simply play fewer of them.

It is a text file with one JSON object on each line. `...` stands for more:

```text
{"format":18}
{"label":{"battle_id":"...","turn":4,"is_over":false,"winner":null,"saved_at":...}}
{"battle_setup":{"seed":"3","max_turns":20,"rules":{...},"map":{...},"units":[...]}}
{"order":{"type":"overwatch","unit":2}}
{"replay_checksum":{"algo":"sha2-256","value":"..."}}
{"file_checksum":{"algo":"sha2-256","value":"..."}}
```

| Line | What it is |
| --- | --- |
| `format` | The version of the file format. It goes up when [old saves cannot be read any more](adr/0006-old-saves-keep-working.md#three-numbers-that-go-up). |
| `label` | What the list of saves shows, such as the turn and who won. The list reads only these first two lines, so it is quick. The label repeats what the orders say anyway. So a rule MUST NOT depend on it: a battle works out for itself whether it is over. |
| `battle_setup` | How the battle started. The seed is text and not a number, because [many programs round large numbers](adr/0008-secret-seeds-and-chacha20.md#decision). |
| `order` | One line for each order, here a unit that goes on overwatch, which means that it waits for somebody to come into view |
| `replay_checksum`, `file_checksum` | See below |

A **checksum** is a short number worked out from a long text. When a single letter of the text changes, the checksum comes out
completely different. So you can write it down, work it out again later, and compare. Ours is made with SHA2-256, a well-known
way to do that ([Wikipedia](https://en.wikipedia.org/wiki/SHA-2)).

Loading asks five questions, in this order. At the first "no", it stops and tells the player what is wrong:

1. **Is the file intact?** `file_checksum` covers every byte in the lines above it. A damaged file is noticed here.
2. **Can this sim engine open it?** The `format` has to be the one that it knows.
3. **Does the setup make sense?** Two units on the same tile would not, for example.
4. **Is every order allowed?** Nobody can move after they died, for example.
5. **Did it come out the same?** `replay_checksum` covers all events, which are not in the file. We have just played the battle
   again, so we have its events, and can work the checksum out once more. (When she saves, she has the events too, because the battle
   was just played.) The file is fine, because of question 1. So if this
   one is wrong, the rules have changed since the battle was saved.

**Beside each save is a log.** No battle needs it to load. It has what playing the orders again cannot tell: which build of the game it
was, why a bot gave an order, what was refused, a call that meant another battle, and every crash, with the file, the line and the
functions that led there. Both files are in a folder that has the ID of the battle as its name.

### The saves of the browser game

They are recordings: one file with every event, and not only with the orders. That is from before the `SimMediator`. Its
format has a number of its own.

[ADR0006](adr/0006-old-saves-keep-working.md) says what we promise about old saves.

## How it is tested

This runs everything. It takes about a minute and a half on a computer with 8 processors, and longer on a smaller one:

```bash
uv run check.py
```

**For every test, ask which mistake it would find that nothing else finds.** If the answer is none, we delete the test. So each
kind of test has its own job:

| Which mistake | What notices it |
| --- | --- |
| A rule is broken | The written tests in [`engine/tests/rules`](../engine/tests/rules), one file for each part of [the rules](rules.md). `cargo test` has to notice it alone, without a comparison with Python. |
| A rule changes, and saved battles break | Small [saved battles](../engine/tests/recordings) in which rare things happen, such as a building that falls on both teams. Both sim engines and the `SimMediator` have to play them exactly as they did. |
| The two sim engines differ | `compare_maps.py`, `compare_engines.py` and `compare_fights.py` in [`tests`](../tests). [ADR0003](adr/0003-python-engine-as-witness.md#how-they-are-compared) says what each of them compares. |
| Both sim engines are wrong in the same way about who sees whom | [`slow_sight.py`](../tests/slow_sight.py), a third program for sight alone |
| The `SimMediator` tells a player something wrong, or a battle goes on in another way after loading | `compare_mediator.py` in [`tests`](../tests) gives her and `games.py` the same battles and orders. It calls her through the Adapter. It goes away together with the web page, and then only her written tests are left. |
| A program in C++ gets another answer than she gives, loses memory, or ends because of a panic | [`engine/adapter/tests/cpp`](../engine/adapter/tests/cpp) builds a small program in C++ and plays whole battles with it. On Linux, AddressSanitizer watches it. That is a part of the compiler, and stops a program that uses memory in a wrong way or never gives it back. |
| What Unreal is told to draw is not true, or an event has no text | [`engine/scene/tests`](../engine/scene/tests/scenes) follows hundreds of battles as a game does, and compares with the sim engine after every order, for both teams |
| Another computer gives other battles | [`check_fingerprints.py`](../tests/check_fingerprints.py) plays 600 battles and boils them down to one number, which has to be the same everywhere. And [`clippy.toml`](../engine/clippy.toml) forbids what can differ between computers, such as the clock. |
| Somebody learns what their team does not know | `secrets.rs`, `knowledge.rs` and `views.rs` among the written tests, and `test_games.py` and `test_server.py` for the browser |
| The browser shows something that is not true | `test_viewer.py`, and [`viewer/tests`](../viewer/tests) |
| A place is drawn wrong | `test_places.py` |
| The game in Unreal does not build, shows something that is not true, a click hits the wrong thing, or somebody has to wait too long | [`screen.py`](../unreal/screen.py), a part of `unreal/build.py`. `check.py` does not run it, because it needs Windows, Unreal and several minutes. [Here](#how-the-game-in-unreal-is-checked) is how it works. |
| A new kind of tile or obstacle has no color in Unreal, or a color there is not the one in [the document](colors.md) | `test_unreal.py` |
| In the finished game in Unreal, a battle goes another way than outside, a panic ends the game, a save loads too slowly, a file of the library is missing, or the seed gets into a file where it must not be | [`battles.py`](../unreal/battles.py), a part of `unreal/build.py` |
| A link in a document, or a pointer in a comment, leads to something that is gone | `test_links.py` |

Python has written tests only for what Rust does not have, such as the browser's games and the drawings of places.

**What no test notices:** when both sim engines make the same ugly map, when a bot chooses worse than it could, or when a color
or a position in the browser is off. So look at those yourself after a change.

## Names from the book of design patterns

If you know [design patterns](https://en.wikipedia.org/wiki/Software_design_pattern), which are names for solutions that come
up again and again, these say the same in short. If you do not, you miss nothing:

- The `SimMediator` is a **Mediator**: the others talk to her, and not to each other.
- `Battle` is a **Facade**: one simple front for many parts behind it.
- An order is a **Command**: something to do, as data that can be saved and done again.
- The sim engine is a **Functional Core**, which only calculates. Everything around it is the **Imperative Shell**, which reads
  files, talks to the network and draws.

## More

- [glossary.md](glossary.md): the words that mean something special here.
- [rules.md](rules.md): the rules of a battle. They decide which sim engine is right.
- [adr](adr/README.md): the big decisions, and what we did not choose.
- [speed.md](speed.md): how fast it is, and what is worth trying.
- [posters](posters): every field of a save and every type, to print on paper.
- [pictures.py](pictures/pictures.py) draws the pictures here.
