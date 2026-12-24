# Xpired

Xpired is a turn-based squad tactics game for one player, free and open source. You lead four soldiers
against five aliens. Good cover, a clear view and a little luck decide who goes home.

It is inspired by the X-COM series, from the 1994 original through the modern Firaxis games.

![The player's turn in a battle around a courtyard house, seen from above. A dotted line shows where a soldier could go, and two aliens show the chance to hit them.](docs/pictures/battle.png)

*Your turn. Kowalski, the K, can walk to any of the blue tiles, or shoot one of the two green aliens. A cross
marks where somebody died, and the dark ground is out of sight.*

**You can play it today.** It runs on your own computer and opens in your browser, with simple 2D graphics.
For now it is single battles against one kind of alien. 3D graphics come later.

## What is special about it

- **A new map for every battle,** in 20 kinds of places, from a Greek island village to a secret submarine base.
- **Buildings you can fight in, on and through.** Shoot through windows, climb onto the roof, or blow away the
  walls until the house comes down.
- **Opponents that never cheat.** The computer knows only what its own side has seen or heard.
- **Every battle can be replayed exactly,** down to the shot that missed at point-blank range.
- **Loading takes less than half a second.** If you remember the loading screens, you know why that matters.

## Play

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 26 or newer. Then get the game, and
open a terminal in its folder:

```bash
git clone https://github.com/SixbucksSolutions/xpired && cd xpired
```

**On Windows,** with PowerShell 7, this starts everything and opens a battle in your browser. Press Ctrl+C to
stop.

```powershell
./play.ps1
```

**On Linux or macOS,** start the game in one terminal:

```bash
uv run xpired serve
```

And start its page in a second one:

```bash
cd viewer && npm ci && npm run dev
```

Now open <http://127.0.0.1:8771>.

Point at a highlighted tile to see the way there, and click to move. Click an alien to shoot. Each soldier has
two actions a turn, and a shot ends the soldier's turn, so move first. [How to play](docs/playing.md) has the
rest: weapons, grenades, doors, overwatch and all keys.

## Where you fight

Every building is designed by hand, and the land around it is random. So the same farmhouse may stand by a creek
in one battle and in the woods in the next.

<details>
<summary><b>All 20 kinds of places, and what a fight there is like</b></summary>

| Place | What a fight there is like |
| --- | --- |
| Farm | Stone walls, hedges and trees, and sometimes a stream with only a few crossings |
| Town | Shops and homes along straight streets, with parked cars for cover |
| Industrial park | Lanes between containers and warehouses with few windows |
| Alaskan antenna field | Long lanes between the masts, and dense spruce forest around them |
| Andean village | Low stone walls everywhere, so whoever attacks always has one more to climb |
| Antarctic station | Open snow without cover, and warm buildings with two or three doors |
| Australian outback | Fences to climb around the sheds, and bare red dirt between them |
| Chinese courtyard lanes | High blank walls, so a court stays a secret until a squad is inside it |
| Desert highway | Motels and diners along the road, and open desert between them |
| Desert test range | Huge hangars, canvas that tears open, and a cold laboratory with four ways in |
| Dutch polder | Canals stop feet but not bullets, so bridges and locks decide the fight |
| East African savanna | Cover comes in islands of rocks and trees, with long dashes between them |
| Greek island village | Few small windows, so squads use doors, passages and the flat roofs |
| Honolulu neighborhood | Wooden houses, open carports and low walls of lava rock |
| Italian lagoon city | Canals nobody can walk, and small bridges everybody wants to hold |
| Japanese old town | Paper walls that hide a squad until the first hit |
| Moroccan old city | Thick mud walls and short views, with flat roofs that look down into the courts |
| Secret submarine base | A black channel through the rock, crossed on bridges or over the submarine |
| Singapore housing estate | Open ground floors under the buildings, and canals under the streets |
| Thai river village | Wooden houses on posts, reached by narrow boardwalks over the water |

</details>

A place is a small text drawing, so you can add your own. [`farm.py`](src/xpired/places/farm.py) has examples,
and [`drawing.py`](src/xpired/drawing.py) explains the letters.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/who-is-who-dark.svg">
  <img alt="The screen and the bots send orders to the SimMediator, which passes them on to the sim engine. The sim engine decides what happens. The SimMediator tells each side only what it learned." src="docs/pictures/who-is-who-light.svg">
</picture>

The sim engine decides what happens, and does not know how a battle looks. The screen shows what happened, and
knows no rules. So 3D graphics can take the place of the browser page without touching a rule. The SimMediator
stands between them, and makes sure that nobody learns more than their side has seen.

Every battle grows from one number, its seed. The same seed and the same orders always give the same battle, on
every computer. So the start and the orders are enough to bring back a whole battle.

**There are two sim engines, and they check each other.** The game you play today uses the first one. It is in
Python, where a new rule is quick to try. The second one is in Rust, about 16 times as fast, and will take over
later. Every test run plays the same battles on both, and the smallest difference counts as an error.

## Where it is going

| Step | Goal | Where it stands |
| --- | --- | --- |
| 1 | All rules in Python, and a simple page to play them | You can play it |
| 2 | The same rules in Rust, fast and made to last | Done, but the game does not use it yet |
| 3 | 3D graphics, probably with Unreal Engine 5 | Not started |

## For developers

- [How Xpired is built](docs/architecture.md): the parts, a battle from the inside, and what a save holds
- [The rules](docs/rules.md), exactly as both sim engines follow them
- [Decisions](docs/adr), with the reasons and what we did not choose
- [Speed](docs/speed.md): what we measured, and what did not help
- [How to write for Xpired](WRITING.md): who reads our comments and documents, and what helps them
- [AGENTS.md](AGENTS.md): how people and AI agents work on this project

These work without the browser:

| Command | What it does |
| --- | --- |
| `uv run xpired battle --seed 7` | Lets the computer play both sides of a battle, and saves a recording |
| `uv run xpired verify FILE` | Plays a recording again and compares every event |
| `uv run xpired batch --count 200` | Lets the computer play many battles, and says who won |
| `uv run check.py` | Runs every check and every test. It also needs [Rust](https://rustup.rs/) |

## License

Xpired is available under the [MIT License](LICENSE).

Xpired is an independent project with its own code, art and characters. It is not affiliated with or
endorsed by the makers of the X-COM or XCOM games. Those names are trademarks of their respective owners.
