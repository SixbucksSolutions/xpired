# Colors of the 3D graphics

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

A player has to see at a glance who stands where. In our first try with Unreal, everything looked washed out. So the colors here are
not a matter of taste: some are pinned, because people expect them, and a program worked out the others.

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
- What is out of view SHOULD get colors of its own. A gray veil moves sand and snow into the middle. About 0.015 is right for a dark ground, 0.045 for a bright
  one, and 0.15 for things.

These are colors on the screen. Light and shade change them in Unreal, so the finished picture decides, and not this page.

## Pinned colors

People expect grass to be green and water to be blue, and trees have to be another green than grass. The weakest figure is the one of
all signs that has the least contrast there, with its fill or a line around it.

| Pinned | Color | Luminance | Weakest figure on it |
| --- | --- | --- | --- |
| Grass | `#074403` | 0.042 | 7.4 to 1 |
| Crops | `#393f00` | 0.044 | 7.2 to 1 |
| Water | `#00336b` | 0.034 | 8.1 to 1 |
| Street | `#282b2f` | 0.024 | 9.2 to 1 |
| Pavement | `#383c3f` | 0.044 | 7.2 to 1 |
| Dirt | `#47290e` | 0.030 | 8.5 to 1 |
| Floor | `#4b381c` | 0.044 | 7.2 to 1 |
| Roof | `#541911` | 0.026 | 8.9 to 1 |
| Sand | `#b79d65` | 0.350 | 7.5 to 1 |
| Snow | `#aeb6bc` | 0.460 | 9.6 to 1 |
| Wall | `#b6b1a7` | 0.440 | 9.2 to 1 |
| Stone | `#989ca0` | 0.330 | 7.2 to 1 |
| Metal | `#8eaec2` | 0.400 | 8.5 to 1 |
| Wood | `#c59061` | 0.325 | 7.1 to 1 |
| Door | `#e08256` | 0.325 | 7.1 to 1 |
| Glass | `#90d3df` | 0.580 | 11.9 to 1 |
| Bush or tree | `#5fb45b` | 0.360 | 7.7 to 1 |
| Soldier | `#a9d5fb` | 0.630 |  |
| Alien | `#fc2a2d` | 0.225 |  |
| Warning | `#fecf3f` | 0.660 |  |
| Text | `#f9f9f9` | 0.950 |  |

- Street is also for cobbles, water for creeks and fords, dirt for mud and tracks, and floor for decks and stairs. Metal is also for vehicles.
- A warning comes in stripes with the color of the outline, like the tape around a building site. Text stands on a plate in the color of the outline.
- **Soldiers are blue and aliens are red,** as in every wargame, where people say blue force and red force. The red is as strong as a screen can show it.
- Tiles to walk to have a frame in the color of the soldiers. A marker is the outline of an alien with all of its lines, and is not filled.

## The font

Everything that a player reads is in Inter, in the game too. A number says what it means: "65% to hit", and not "65%".

## Free colors

Count how many more colors the battle needs, and take that row. All colors of a row lie as far as possible from each other, from the signs and
from every bright thing, also for people who see red, green or blue badly.

| Free colors | Take these | Smallest distance |
| --- | --- | --- |
| 1 | `#31fdac` | 0.094 |
| 2 | `#c0ffb2`, `#2aea9e` | 0.077 |
| 3 | `#cbd498`, `#c0ffb2`, `#52efcc` | 0.069 |
| 4 | `#cbd498`, `#d8f283`, `#bdffbe`, `#52efcc` | 0.061 |
| 5 | `#fff358`, `#d0d396`, `#baf898`, `#7affca`, `#46e6c4` | 0.060 |
| 6 | `#fff358`, `#cbd498`, `#bdee89`, `#bbffc8`, `#46e6c4`, `#9bedf1` | 0.054 |

Nothing needs one today. The first one is for the next thing that has to stand out, such as a third team. A distance of 0.02 is about the least that people notice when two colors touch. For small figures that are far apart on the
screen, it takes much more. So from two free colors on, the table says something else than you may hope: **they are all shades of green and yellow, and hard to tell
apart.** Everything that bright looks alike to somebody who does not see all colors. If you need another kind of figure, give it another shape or a pattern first.

## Change something

[`colors.py`](pictures/colors.py) makes both tables and the picture. Change the pinned colors at its top, run it, and copy the tables to this page. It needs
the font Inter, as its first lines say:

```bash
uv run --script docs/pictures/colors.py
```

![Every sign on every kind of ground, each with its dark outline](pictures/colors.png)
