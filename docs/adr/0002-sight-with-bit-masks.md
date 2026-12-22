# ADR0002 · Work out sight with bit masks

**Replaced by [ADR0005](0005-sight-with-real-heights.md) · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A long battle has to load in less than half a second, and most of that time went into
working out what every unit sees. How should the engine do that?

## Decision

For each place around a unit, the engine knows ahead of time which tiles a wall there
hides. It keeps them as the bits of one large number. A look around then combines the
numbers of the walls that are really there, and every bit still at zero is a tile the
unit sees. The floor of the map is kept as bits too, one number for each row, so tiles
that do not exist drop out in one step.

- Sight MUST be mutual: if one unit sees another, the other one can see it too.
- Sight MUST use whole numbers only.
- `visible_from` and `sight_line` MUST agree. They work in different ways, and
  `tests/test_sight.py` compares them.

## Why

The first version followed a line to every tile and checked each wall on the way. On the
same map, a look around took 3.0 milliseconds that way and takes 0.3 now.

| Option | Why not |
| --- | --- |
| Shadowcasting | Sight is not mutual. [One comparison](https://www.roguebasin.com/index.php/Comparative_study_of_field_of_view_algorithms_for_2D_grid_based_worlds) found that error on 7 percent of the tiles outdoors. |
| [FastLOS](https://www.roguebasin.com/index.php/FastLOS) | It is mutual and fast, but approximate. |
| The sight checks of a graphics engine | They use the shapes of 3D models and fractions, so a new model could change who gets shot. |

None of these knows about low walls, two levels or leaning around a corner either.

The idea is not new. Chess programs have used [bitboards](https://en.wikipedia.org/wiki/Bitboard)
to handle a whole board in one step for decades, and FastLOS uses bits to answer who sees whom.

## When to reopen

Look at this again for the wave 2 engine, for maps with more than two levels, or if units
need to see much farther. The table grows with the square of the distance.
