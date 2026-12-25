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
- Walls, crates and other things are bright, with dark lines along their edges. They SHOULD have 3 to 1 against the ground.
- **A player MUST NOT need color to tell two things apart.** Soldiers and aliens have different shapes, and so do a marker and a unit, or a door and a wall. Some
  people cannot tell red from green.
- What is out of view SHOULD get colors of its own. A gray veil moves sand and snow into the middle. About 0.015 is right for a dark ground, 0.045 for a bright
  one, and 0.15 for things.

These are colors on the screen. Light and shade change them in Unreal, so the finished picture decides, and not this page.

## Pinned colors

People expect grass to be green and water to be blue, and trees have to be another green than grass. The weakest figure is the one of all signs and the first
free color that has the least contrast there, with its fill or its outline.

| Pinned | Color | Luminance | Weakest figure on it |
| --- | --- | --- | --- |
| grass | `#074403` | 0.042 | 7.4 to 1 |
| crops | `#393f00` | 0.044 | 7.2 to 1 |
| water | `#00336b` | 0.034 | 8.1 to 1 |
| street | `#282b2f` | 0.024 | 9.2 to 1 |
| pavement | `#383c3f` | 0.044 | 7.2 to 1 |
| dirt | `#47290e` | 0.030 | 8.5 to 1 |
| floor | `#4b381c` | 0.044 | 7.2 to 1 |
| roof | `#541911` | 0.026 | 8.9 to 1 |
| sand | `#b79d65` | 0.350 | 7.5 to 1 |
| snow | `#aeb6bc` | 0.460 | 9.6 to 1 |
| wall | `#b6b1a7` | 0.440 | 9.2 to 1 |
| stone | `#989ca0` | 0.330 | 7.2 to 1 |
| metal | `#8eaec2` | 0.400 | 8.5 to 1 |
| wood | `#c59061` | 0.325 | 7.1 to 1 |
| door | `#e08256` | 0.325 | 7.1 to 1 |
| glass | `#90d3df` | 0.580 | 11.9 to 1 |
| bush or tree | `#5fb45b` | 0.360 | 7.7 to 1 |
| soldier | `#a9d5fb` | 0.630 |  |
| warning | `#fecf3f` | 0.660 |  |
| text | `#f9f9f9` | 0.950 |  |

- `street` is also for cobbles, `water` for creeks and fords, `dirt` for mud and tracks, and `floor` for decks and stairs. `metal` is also for vehicles.
- `warning` comes in stripes with the color of the outline, like the tape around a building site. `text` stands on a plate in the color of the outline.
- Tiles to walk to have a frame in the color of the soldiers.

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

**The aliens have the first one.** A distance of 0.02 is about the least that people notice when two colors touch. For small figures that are far apart on the
screen, it takes much more. So from two free colors on, the table says something else than you may hope: **they are all shades of green and yellow, and hard to tell
apart.** Everything that bright looks alike to somebody who does not see all colors. If you need another kind of figure, give it another shape or a pattern first.

## Change something

[`colors.py`](pictures/colors.py) makes both tables and the picture. Change the pinned colors at its top, run it, and copy the tables to this page:

```bash
uv run --script docs/pictures/colors.py
```

![Every sign and the first free color on every kind of ground, each with its dark outline](pictures/colors.png)
