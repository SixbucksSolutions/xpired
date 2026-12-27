# Who owns what, and thank you

Xpired is our own work, and free for everybody under the [MIT License](LICENSE). But we build on the work of many
others, and we name their products. This page says what belongs to whom.

**Xpired is an independent project.** It is not affiliated with, approved by, sponsored by or endorsed by anybody on this page.
We use their names only to say what we mean, and we use none of their logos. The MIT License covers our work, and gives nobody a
right to their names, logos or products.

## The games that inspired us

Without X-COM, there would be no Xpired. **Thank you** to Julian Gollop, Nick Gollop and everybody else at Mythos Games
and MicroProse for *UFO: Enemy Unknown* from 1994, which is called *X-COM: UFO Defense* in North America. And thank you to
everybody at Firaxis Games for *XCOM: Enemy Unknown*, *XCOM 2* and many nights without enough sleep.

XCOM, XCOM 2, 2K, Firaxis Games and their logos are trademarks of Take-Two Interactive Software, Inc., the company that
Firaxis belongs to. X-COM is a registered trademark of Take-Two too.

None of their code, art, maps, music or text is in Xpired.

## Unreal Engine

Our game is made with Unreal Engine 5. **Thank you** to Epic Games for a tool of this size that a small free project can
use, and for the source code that comes with it.

Unreal is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere. Unreal
Engine comes from Epic under [an agreement of its own](https://www.unrealengine.com/eula/unrealengine), and not under
our license. None of Epic's code or content is in this repository. Whoever wants to build the game gets Unreal from
Epic, and agrees to Epic's terms.

Every project in Unreal needs a few small files, and they can be written in only about one way. So five of ours look much
like those in Epic's template *TP_Blank*: `Xpired.uproject`, `Xpired.Target.cs`, `XpiredEditor.Target.cs`, `Xpired.Build.cs` and
`Xpired.cpp`, all in the folder [`unreal`](unreal). We wrote them ourselves and had read the template before, and we thank Epic for it. If
Epic wants something in them changed, we are happy to do that.

## Microsoft

**Thank you** to Microsoft for the C++ compiler that most people call MSVC, and for Pyright and PowerShell.

Direct3D, Microsoft, PowerShell, Visual C++, Visual Studio and Windows are trademarks of the Microsoft group of companies.

## Amazon and NVIDIA

Some of our builds and tests run on rented computers in Amazon EC2, with graphics cards by NVIDIA. **Thank you** to both. Nothing
by them is in this repository.

- Amazon Web Services, AWS and Amazon EC2 are trademarks of Amazon.com, Inc. or its affiliates.
- NVIDIA is a trademark and/or registered trademark of NVIDIA Corporation in the U.S. and other countries.

## Languages and systems

**Thank you** to everybody who makes these, many of them in their free time.

- Linux® is the registered trademark of Linus Torvalds in the U.S. and other countries.
- Python is a trademark of the Python Software Foundation.
- Rust and Cargo are trademarks of the Rust Foundation.
- Vulkan is a registered trademark of the Khronos Group Inc. We only compare it with something else, and do not use it.

## Libraries, tools and a font

Each of these has a license of its own, and belongs to the people who made it. **Thank you** to all of them.

- **Libraries in Rust:** serde, serde_json, getrandom, sha2, uuid, proptest, cc and pprof, with everything that they need themselves.
  pprof is by the TiKV Project Authors, under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). It only measures our
  code, and nothing of it is in the game.
  [This table](docs/adr/0007-rust-for-the-wave-2-engine.md#crates) has the license of each and what we use it for, and
  [Cargo.lock](engine/Cargo.lock) has the complete list.
- **rustup,** which installs Rust, by Diggory Blake, the Mozilla Corporation and the Rustup contributors, under the Apache License 2.0 or the
  MIT License.
- **Tools for Python:** uv and Ruff from Astral, pytest and Hypothesis. ReportLab, fontTools and HarfBuzz draw our posters and
  pictures, NumPy works out our colors in OKLab, which is by Björn Ottosson, and Pillow reads those that our game in Unreal takes of itself.
- **Tools for C++:** clang-format and clang-tidy from the LLVM Project, under the
  [Apache License 2.0 with LLVM Exceptions](https://llvm.org/LICENSE.txt), and [Cppcheck](https://cppcheck.sourceforge.io/) by Daniel Marjamäki
  and everybody who works on it with him, under the GNU General Public License 3. The Scientific Software Center in Heidelberg
  packs the first two for Python, and msclock the third. They only check our code, and nothing of them is in the game.
- **The font Inter,** in the pictures of our documents and in our game. [A copy](vendored/typefaces/inter/README.md) is in this repository. It is
  by Rasmus Andersson and the Inter Project Authors, under the
  [SIL Open Font License 1.1](https://openfontlicense.org/).
- **Claude,** the AI by Anthropic. It wrote most of the code and the documents here.

## Is something of yours in here?

We wrote this page in good faith, and looked up who owns what as well as we could. Still, we may have forgotten you, or
have something wrong.

**If something in this repository is yours, or comes too close to it, and you want it changed or gone, tell us.** We are
happy to do that, and nobody needs a lawyer for it. Please
[open an issue](https://github.com/SixbucksSolutions/xpired/issues/new).
