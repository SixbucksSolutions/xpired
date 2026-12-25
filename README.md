# Xpired

**A turn-based squad tactics game for one player, free and open source.** You lead four soldiers against five
aliens. Good cover, a clear view and a little luck decide who goes home. It is inspired by the X-COM series.

![The player's turn in a battle around a courtyard house, seen from above. A dotted line shows where a soldier could go, and two aliens show the chance to hit them.](docs/pictures/battle.png)

*Your turn. Kowalski, the K, can walk to any of the blue tiles, or shoot one of the two green aliens. A cross
marks where somebody died, and the dark ground is out of sight.*

You can play it today, in your browser, with simple 2D graphics. For now it is single battles against one kind
of alien. 3D graphics come later.

- **A new map for every battle,** in [20 kinds of places](docs/playing.md#where-you-fight).
- **Buildings you can fight in, on and through,** until the house comes down.
- **Opponents that never cheat.** The computer knows only what its own team has seen or heard.
- **Loading takes less than half a second.** If you remember the loading screens, you know why that matters.

## Play

1. Install [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 26 or newer.
2. Get the game:

   ```bash
   git clone https://github.com/SixbucksSolutions/xpired && cd xpired
   ```

3. **On Windows,** start it with PowerShell 7. A battle opens in your browser. Ctrl+C stops it.

   ```powershell
   ./play.ps1
   ```

   **On Linux or macOS,** start the game in one terminal:

   ```bash
   uv run xpired serve
   ```

   Start its page in a second one, in the same folder, and open <http://127.0.0.1:8771>:

   ```bash
   cd viewer && npm ci && npm run dev
   ```

**Your first turn:** click a highlighted tile to move, and click an alien to shoot. Each soldier has two actions,
and a shot ends the soldier's turn, so move first. [How to play](docs/playing.md) has the rest.

## Tell us

Found a bug? Have an idea, a question or a good story from a battle?
**[Open an issue](https://github.com/SixbucksSolutions/xpired/issues/new), we would love to hear it.** For a bug, zip
the newest file from the folder `saves` and drop it in. It holds the whole battle, so we can play it again exactly as
it went.

## Make it your own

You may change Xpired, build on it and even sell what you make. [This page](docs/forking.md) helps you to start.

## License

Xpired is available under the [MIT License](LICENSE).

Xpired is an independent project with its own code, art and characters. It is not affiliated with or
endorsed by the makers of the X-COM or XCOM games. [Who owns what, and thank you](NOTICE.md) names them, and everybody
else whose work we build on.
