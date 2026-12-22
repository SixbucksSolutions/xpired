# Xpired

Xpired is an open-source, turn-based squad tactics game inspired by the
X-COM series, from the 1994 original through the modern Firaxis games.
You lead a small squad against an alien force on maps where cover, line of
sight and the next roll of the dice decide who goes home.

**Status: early in wave 1.** Two computer-controlled squads can fight one
battle on a small farm at night, and you can watch it in a browser. You cannot
give orders yet.

## Watch a battle

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 26
or newer. On Windows, with PowerShell 7:

```powershell
./play.ps1
```

This starts the engine and the viewer, then opens your browser. Press Ctrl+C to
stop both. On other systems, run `uv run xpired serve` in one terminal, and
`npm ci` followed by `npm run dev` in the `viewer` folder in another.

Pause and step through the battle, or click a line in the log to jump to it.
**See as** switches between everything that happened and what one side could
see at the time.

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
| 2 | A cleanroom rewrite of the engine in a language chosen for the long term | Can it be fast and well structured? |
| 3 | A full graphics engine on top | Can it look and feel like a finished game? |

Wave 1 favors speed of change over speed of execution. Its code is meant to be
replaced. What carries forward is what it teaches us, along with the recorded
battles that the next engine is tested against.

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
