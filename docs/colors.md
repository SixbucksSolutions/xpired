# Colors of the 3D graphics

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

A player has to see at a glance who stands where. In our first try with Unreal, everything looked washed out. So the colors here are
not a matter of taste: some are pinned, because people expect them, and a program worked out the others.

The game gets real light later, and [ADR0010](adr/0010-a-scale-model-in-real-light.md) says what happens to these colors then.

## The principle

**Every figure is bright and has a dark outline, and no ground has a medium brightness.**

WCAG, the usual rules for pages that everybody can read, measures the contrast of two colors with their luminance, which is how bright they
are, from 0 for black to 1 for white. 21 to 1 is the most there is, and 7 to 1 is the strictest level, AAA. A bright figure has 7 to 1 on a dark
ground, and its dark outline has 7 to 1 on a bright ground. On a medium one, neither has.

- The luminance of a ground SHOULD be at most 0.045 or at least 0.33.
- That of a figure SHOULD be at least 0.62. The outline is `#080a0e`.
- A figure that cannot be that bright gets a second line, in the color of the text, between its color and the dark outline. **The aliens need one,** because a
  strong red is never bright: `#ff0000` has a luminance of 0.21.
- Walls, crates and other things are bright, with dark lines along their edges. They SHOULD have 3 to 1 against the ground.
- **A player MUST NOT need color to tell two things apart.** Soldiers and aliens have different shapes, and so do a marker and a unit, or a door and a wall. Some
  people cannot tell red from green.
- What is out of view SHOULD get colors of its own: the same hue, and about 0.01 for a dark ground, 0.045 for a bright one, and 0.15 for things. A gray veil over
  everything moves sand and snow into the middle.
- The dead SHOULD keep the hue of their team, with a third of its luminance and at most 0.15.

These are colors on the screen. Light and shade change them in Unreal, so the finished picture decides, and not this page.

## Pinned colors

People expect grass to be green and water to be blue, and trees have to be another green than grass. So each ground and thing is pinned to a hue family, such as
the greens that everybody takes for grass, with a range for its strength and its luminance. Inside of these, all colors push each other away, like magnets
with the same pole, until they are at rest. The signs do not move, and push too. That is why the roofs are purple and not red: the aliens are red.

The weakest figure is the one of
all signs that has the least contrast there, with its fill or a line around it.

| Pinned | Color | Red | Green | Blue | Luminance | Weakest figure on it |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Grass | `#134522` | 19 | 69 | 34 | 0.045 | 7.2 to 1 |
| Crops | `#473b04` | 71 | 59 | 4 | 0.045 | 7.2 to 1 |
| Water | `#113197` | 17 | 49 | 151 | 0.045 | 7.2 to 1 |
| Street | `#262c30` | 38 | 44 | 48 | 0.024 | 9.2 to 1 |
| Pavement | `#363d42` | 54 | 61 | 66 | 0.045 | 7.2 to 1 |
| Dirt | `#432314` | 67 | 35 | 20 | 0.024 | 9.2 to 1 |
| Floor | `#423200` | 66 | 50 | 0 | 0.034 | 8.1 to 1 |
| Roof | `#3b235d` | 59 | 35 | 93 | 0.029 | 8.6 to 1 |
| Sand | `#d8b781` | 216 | 183 | 129 | 0.500 | 10.4 to 1 |
| Snow | `#cecece` | 206 | 206 | 206 | 0.620 | 12.6 to 1 |
| Wall | `#b6b4ad` | 182 | 180 | 173 | 0.455 | 9.5 to 1 |
| Stone | `#9a9a9a` | 154 | 154 | 154 | 0.325 | 7.1 to 1 |
| Metal | `#7e9ebe` | 126 | 158 | 190 | 0.325 | 7.1 to 1 |
| Wood | `#b8946c` | 184 | 148 | 108 | 0.325 | 7.1 to 1 |
| Door | `#fc9417` | 252 | 148 | 23 | 0.420 | 8.9 to 1 |
| Glass | `#39c3df` | 57 | 195 | 223 | 0.450 | 9.4 to 1 |
| Bush or tree | `#5bc235` | 91 | 194 | 53 | 0.413 | 8.7 to 1 |
| Soldier | `#a9d5fb` | 169 | 213 | 251 | 0.630 |  |
| Alien | `#fc2a2d` | 252 | 42 | 45 | 0.225 |  |
| Warning | `#fecf3f` | 254 | 207 | 63 | 0.660 |  |
| Text | `#f9f9f9` | 249 | 249 | 249 | 0.950 |  |

- Street is also for cobbles, water for creeks and fords, dirt for mud and tracks, and floor for decks and stairs. Metal is also for vehicles.
- A warning comes in stripes with the color of the outline, like the tape around a building site. Text stands on a plate in the color of the outline.
- **Soldiers are blue and aliens are red,** as in every wargame, where people say blue force and red force. The red is as strong as a screen can show it.
- Tiles to walk to have a frame in the color of the soldiers. A marker is the body of an alien without its head, with all of its lines, and is not filled.

## The font

Everything that a player reads is in Inter, in the game too. A number says what it means: "65% to hit", and not "65%".

## Free colors

Count how many more colors the battle needs, and take that row. All colors of a row lie as far as possible from each other, from the signs and
from every bright thing, also for people who see red, green or blue badly.

| Free colors | Take these | Smallest distance |
| --- | --- | --- |
| 1 | `#31fdac` | 0.094 |
| 2 | `#c4f3c4`, `#55f386` | 0.072 |
| 3 | `#cff48a`, `#2aea9e`, `#85fec2` | 0.065 |
| 4 | `#fff358`, `#baf898`, `#2aea9e`, `#7affca` | 0.061 |
| 5 | `#fff358`, `#bbffc8`, `#2aff98`, `#6ae5aa`, `#dee8fc` | 0.057 |
| 6 | `#fae3d7`, `#d9fe15`, `#bfe1ac`, `#9dfe87`, `#4aea7e`, `#ceecfe` | 0.052 |

Nothing needs one today. The first one is for the next thing that has to stand out, such as a third team. A distance of 0.02 is about the least that people notice when two colors touch. For small figures that are far apart on the
screen, it takes much more. So from two free colors on, the table says something else than you may hope: **they are all shades of green and yellow, and hard to tell
apart.** Everything that bright looks alike to somebody who does not see all colors. If you need another kind of figure, give it another shape or a pattern first.

## Change something

[`colors.py`](pictures/colors.py) makes both tables and the picture. Change the hue families at its top, run it, and copy the tables to this page. It needs
the font Inter, as its first lines say:

```bash
uv run --script docs/pictures/colors.py
```

![Every sign on every kind of ground, each with its dark outline](pictures/colors.png)
