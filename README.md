# Xpired

**A turn-based squad tactics game for one player, free and open source.** You lead four soldiers against five
aliens. Good cover, a clear view and a little luck decide who goes home. It is inspired by the X-COM series.

![The player's turn in a battle, in simple 3D shapes. The soldiers, in light blue, are in and beside a house, and a red alien stands in the street between two houses. Above the alien is written: Lurker A, 60% to hit, 70% critical, flanked.](docs/pictures/battle.png)

*Your turn. Vega can walk to any tile with a blue frame, or shoot the alien in the street, who has no cover. The small
bars below a name are health, and the darker part of the map is out of sight.*

It is single battles against one kind of alien, in Unreal Engine 5 and in simple shapes for now. **There is no finished
game to download yet.** You can [build it yourself](#play) on Windows, and that takes some large programs and some patience.

- **A new map for every battle,** in [20 kinds of places](docs/playing.md#where-you-fight).
- **Buildings you can fight in, on and through,** until the house comes down.
- **Opponents that never cheat.** The computer knows only what its own team has seen or heard.
- **Loading takes less than half a second.** If you remember the loading screens, you know why that matters.

## Play

You need a computer with Windows, and these:

- [Git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/) and [Rust](https://rustup.rs/)
- [Unreal Engine](https://www.unrealengine.com/) 5.9, which you get from Epic Games under Epic's own terms
- The Microsoft C++ compiler, from the [Build Tools for Visual Studio](https://visualstudio.microsoft.com/downloads/) with
  "Desktop development with C++"
- The .NET Framework SDK 4.8.1

Then, in PowerShell:

1. Get the code:

   ```powershell
   git clone https://github.com/SixbucksSolutions/xpired
   cd xpired
   ```

2. Build the game. This takes a while, because it also lets a program play the finished game, to check that everything works.

   ```powershell
   uv run python unreal/build.py
   ```

3. Start it. It takes the right half of the monitor on which your mouse is.

   ```powershell
   uv run python unreal/start.py
   ```

**Your first turn:** click a tile with a blue frame to move, and click an alien to shoot. Each soldier has two actions,
and a shot ends the soldier's turn, so move first. Enter ends your turn. [How to play](docs/playing.md) has the rest.

## Tell us

Found a bug? Have an idea, a question or a good story from a battle?
**[Open an issue](https://github.com/SixbucksSolutions/xpired/issues/new), we would love to hear it.** For a bug, zip
the newest folder in `unreal/Saved/played` and drop it in. It holds the whole battle, so we can play it again exactly as
it went, and a log of what the game did.

## Make it your own

You may change Xpired, build on it and even sell what you make. [This page](docs/forking.md) helps you to start.

## License

Xpired is available under the [MIT License](LICENSE).

Xpired is an independent project with its own code, art and characters. It is not affiliated with or
endorsed by the makers of the X-COM or XCOM games. [Who owns what, and thank you](NOTICE.md) names them, and everybody
else whose work we build on.
