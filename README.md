# Xpired

Xpired is an open-source, turn-based squad tactics game inspired by the
X-COM series, from the 1994 original through the modern Firaxis games.
You lead a small squad against an alien force on maps where cover, line of
sight and the next roll of the dice decide who goes home.

**Status: early in wave 1.** You can lead four soldiers against five aliens on
a map that is different every time, or watch two computer-controlled squads fight
it out. There is one kind of alien so far.

## Features

- A new map for every battle, in 20 kinds of places from a Dutch polder to a secret submarine base
- Fights on roofs, on stairs and through windows, in buildings that come down when their walls do
- Computer-controlled squads that never cheat, because they know only what their own side has seen or
  heard
- The same battle from the same seed and orders, every time and on every computer
- Two rules engines, in Python and in Rust, that check each other down to the last byte
- Load times under a tenth of a second with the Rust engine, which the browser game will use next
  - Yes, even when you load a game from ten turns earlier in the mission you are already in.
    **Especially** then. IYKYK.

## Maps

Every battle gets a new map, and the same seed always gives the same one. The
buildings are drawn by hand and the land around them comes from the dice, so a
farmhouse may stand by a creek in one battle and in the woods in the next. A map on
which one squad could not reach the other, or would have to cross open ground for too
long, is thrown away before anybody sees it.

| Kind of map | What a fight there is like |
| --- | --- |
| Farm | Stone walls, hedges and trees, with water that forces squads to a crossing |
| Town | Shops and homes along straight streets, with parked cars for cover |
| Industrial park | Lanes between containers and warehouses with few windows |
| Alaskan antenna field | Long lanes between the masts, and dense spruce forest around them |
| Andean village | Stone terraces up the slope, so a push crosses wall after wall |
| Antarctic station | Everybody sees far across the snow, and warm rooms have two or three doors |
| Australian outback | Rails to vault everywhere near the sheds, and bare red dirt between them |
| Chinese courtyard lanes | High blank walls, so a court stays a secret until a squad is inside it |
| Desert highway | Motels and diners with thin walls, and cactus that falls after one hit |
| Desert test range | Huge hangars, canvas that tears open, and a cold laboratory with four ways in |
| Dutch polder | Canals and ditches stop feet but not bullets, so bridges and locks decide the fight |
| East African savanna | Cover comes in islands of rocks and trees, with long dashes between them |
| Greek island village | Few small windows, so squads use doors, passages and the flat roofs |
| Honolulu neighborhood | Wooden houses that fall apart, open carports and low lava rock walls |
| Italian lagoon city | Canals nobody can walk, and small bridges everybody wants to hold |
| Japanese old town | Paper and bamboo that hide a squad until the first hit |
| Moroccan old city | Thick mud walls and short views, with flat roofs that look down into the courts |
| Secret submarine base | A black channel through the rock, crossed on bridges or over the submarine |
| Singapore housing estate | Open ground floors under the buildings, and canals under the streets |
| Thai river village | Wooden houses on posts, reached by narrow boardwalks over the water |

A place is a small text drawing, so adding one takes minutes.
[`farm.py`](src/xpired/places/farm.py) has examples, and
[`drawing.py`](src/xpired/drawing.py) explains the letters.

## Play

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 26
or newer. On Windows, with PowerShell 7:

```powershell
./play.ps1
```

This starts the engine and the viewer, then opens a battle in your browser.
Press Ctrl+C to stop both. On other systems, run `uv run xpired serve` in one terminal, and
`npm ci` followed by `npm run dev` in the `viewer` folder in another.

Each soldier has two actions a turn. Point at a highlighted tile to see the path
there and the cover it gives, and click to move. Each alien the soldier can shoot
shows the chance to hit, and a click fires.

Point at a wall, a car or a crate to see how well it protects and what can break it.
Bullets chew through a crate or a car, but only an explosion brings down a wall, and
nothing breaks a boulder. Glass walls protect nobody, and any shot through one breaks it and
opens a way in.

A closed door hides what is behind it, unless its top half is glass. Walking through one
opens it, and it stays open. A soldier beside a door can also open or close it for one
action, to look inside first or to shut it behind the squad. Every door swings to one side,
which the text shows when you point at it. It cannot move while somebody or something is in the
way there, and whoever uses it never is. If that is an enemy the squad has not seen, the soldier
finds out by trying, which takes an action and tells both squads where the other one is. A steel
door only breaks in an explosion, and anything breaks the others.

Blow away more than half of the outer and inner walls of a building's ground floor, and it is
about to collapse. Both sides are told, and the map marks it in red. It comes down when the other
side ends its next turn, so everybody has a chance to get out. Whoever is still inside loses 3
health, and whoever is higher up falls and loses 2 for every floor. The walls that were left become
rubble that people can climb over and hide behind.

Some buildings have two or three floors, and stairs that people see, shoot and throw
grenades through. The floor beside them stops all of that. **Floor** lists every level, and
the view follows whoever acts. A soldier or alien on another floor is faint, with an arrow
that points up or down for each floor between. A flat roof can be reached by stairs or a
ladder, and nobody can stand on a steep one or on a tent.

The ground has heights too. Somebody in a ditch is in low cover on every side and can still
shoot over the rim, and the foot of a cliff is high cover. Soldiers climb a small step like a low
wall, but need a slope or a ladder to get up a cliff. A shot from at least one storey
above its target hits more often. Point at a tile to see how high it is,
or press T to turn the ground into a walking map with contour lines.

A grenade can land wherever somebody in the squad can see, as long as it has a way to get there. It
flies past a corner that the soldier can lean around, or over a wall or a low house, but not through
a wall or a ceiling. If glass is in the way, it breaks.

The explosion breaks walls first. After that, a high wall or a floor that still stands protects
whoever is behind it. A low wall does not.

While you aim, the map marks every tile where people would be hurt once the walls have broken, and
circles everybody you know of who stands there. A warning names your own soldiers among them. If the
blast also reaches another floor, a note says how many tiles it hits there.

Every soldier carries a different weapon:

| Weapon | Best at | Drawback |
| --- | --- | --- |
| Rifle | Shooting at any range, even after a move | Does the least damage |
| Shotgun | Finishing an alien up close | Rarely hits from far away |
| Sniper rifle | Hitting anything the squad can see | Needs both actions, and is poor up close |
| Autocannon | Breaking cover, even with a miss | Misses more often |

| Key | What it does |
| --- | --- |
| N | Pick the next soldier who can still act |
| G | Aim a grenade, or put it away |
| O | Go on overwatch, and fire at an alien that moves into view |
| R | Reload |
| D | Open or close a door beside the soldier |
| E | End the turn |
| F and V | Look one floor up, or one floor down |
| T | Color the ground by its height, with a line for every 2 of it |
| Space | Skip ahead to your next decision |
| Left and right arrows | Step back and forward through what happened |

Every order is saved as you give it. Opening the page again continues your last
unfinished battle, and **Saves** lists the others.

**Watch bots** plays a battle without you. **Fog of war** shows only what one side
can see, so aliens appear and vanish as your soldiers move. Turn it off to see
everything, in a bot battle or once your own battle is over. Click a line in the
log to jump to it.

Soldiers see 9 tiles and aliens see 11, unless something stands in the way.
Ground out of sight is dim, and ground nobody on your side has seen yet is
nearly black.

The engine also works without the viewer:

| Command | What it does |
| --- | --- |
| `uv run xpired battle --seed 7` | Fights one battle and saves its recording |
| `uv run xpired verify FILE` | Runs a recording again and compares every event |
| `uv run xpired batch --count 200` | Fights many battles and reports who won |

## How it is being built

The project is planned in waves. Each one settles the biggest open question
before the next one starts.

| Wave | Goal | Question it answers |
| --- | --- | --- |
| 1 | A working game engine in Python, with a simple 2D viewer | Are the rules fun, and is the design sound? |
| 2 | A cleanroom rewrite of the engine in Rust, made for the long term | Can it be fast and well structured? |
| 3 | A full graphics engine on top | Can it look and feel like a finished game? |

Wave 1 favors speed of change over speed of execution. Its code is meant to be
replaced. What carries forward is what it teaches us, along with the recorded
battles that the next engine is tested against.

Wave 2 is a rules engine in Rust
([ADR0007](docs/adr/0007-rust-for-the-wave-2-engine.md)). The proposal for wave 3
is to draw the battle with Unreal Engine 5. Unreal would only send orders and show events, as
the browser viewer does now, and the browser viewer stays. The Rust engine in
`engine` makes the same maps, plays by the same rules and has the same
computer-controlled squads as the Python engine. `check.py` compares them, and
`uv run python tests/compare_speed.py` measures how fast both are.

## Design

**The engine and the viewer are separate programs.** The engine owns every
rule and knows nothing about how a battle is drawn. The viewer is a small web
page written in HTML, CSS and TypeScript that talks to the engine over a local
network port. Either one can be replaced without rewriting the other.

**Every battle is recorded.** The engine turns orders into a list of events,
such as a soldier moving, an alien being spotted or a wall being destroyed.
That list is saved as JSON, so a battle can be watched as it happens or
reviewed afterward as an after-action report.

**Every battle can be replayed exactly.** Each one has a single random seed.
The same seed, setup and orders always produce the same result, including the
shot that missed at point-blank range.

**The first aliens are simple.** Early computer-controlled units follow fixed,
predictable rules. Smarter opponents come after the game itself works.

## License

Xpired is available under the [MIT License](LICENSE).

Xpired is an independent project with its own code, art, story and characters.
It is not affiliated with or endorsed by the makers of the X-COM or XCOM games.
Those names are trademarks of their respective owners.
