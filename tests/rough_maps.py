"""Small random maps with everything in them that matters for sight and movement."""

from dataclasses import replace

from hypothesis import strategies as st

from helpers import crate, door, field, ladder, pane, wall
from xpired.drawing import GRASS, ROOF, TERRAIN, WATER
from xpired.map_data import (
    HIGH,
    LOW,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    Tile,
)

# These maps come from Hypothesis (https://hypothesis.readthedocs.io), a library for tests with
# random input. We describe what a map can look like, and it makes up as many as the test wants.
#
# - A strategy describes values. `st.integers(0, 7)` stands for any of these numbers, and
#   `st.sampled_from(things)` for one of the things in a list. What is in the list several times
#   comes up more often.
# - `draw` takes one value from a strategy.
# - `@st.composite` turns a function that draws many values into a strategy for what it returns,
#   which is a whole map here.
#
# Our own dice could do that too. But Hypothesis remembers what was drawn for a map. When the two
# sim engines disagree on one, it tries again with smaller numbers and shorter lists, for as long as
# they still disagree. This is called shrinking, and what is left is a map with hardly anything on
# it but the mistake. `compare_engines.py` runs all this.
SIZE = 7


@st.composite
def rough_maps(draw: st.DrawFn) -> MapData:
    tiles = draw(_lands())
    places = [tile.position for tile in tiles]
    anywhere = st.builds(
        Edge,
        st.integers(0, SIZE),
        st.integers(0, SIZE),
        st.integers(0, max(at.level for at in places)),
        st.sampled_from([WEST_EDGE, NORTH_EDGE]),
    )
    # How many walls there are at least, and what kinds. A shot has to break glass at a corner only
    # if there is some on both ways around it, so about one map in three has a lot of it.
    many = (10, ["low", "high", "high", "glass", "window", "fence", "door", "open door"])
    least, kinds = draw(
        st.sampled_from([many, many, (30, ["glass"] * 6 + ["high", "high", "window", "fence"])])
    )
    walls = draw(st.lists(st.tuples(anywhere, st.sampled_from(kinds)), min_size=least, max_size=50))
    obstacles = [_on_edge(i, edge, kind, set(places)) for i, (edge, kind) in enumerate(walls)]
    lengths = st.sampled_from([(0, 0), (0, 0), (1, 0), (0, 1)])
    heights = st.sampled_from([2, LOW, HIGH, HIGH])
    some_crates = st.tuples(st.sampled_from(places), lengths, heights)
    crates = draw(st.lists(some_crates, min_size=2, max_size=8))
    for number, (at, (dx, dy), height) in enumerate(crates, start=len(obstacles)):
        both = (at, at._replace(x=at.x + dx, y=at.y + dy))
        on = tuple(each for each in dict.fromkeys(both) if each in places)
        obstacles.append(replace(crate(number, 0, 0, height, hp=1), tiles=on))
    ends = st.tuples(st.sampled_from(places), st.sampled_from(places))
    links = tuple(ladder(a, b) for a, b in draw(st.lists(ends, min_size=1, max_size=3)) if a != b)
    return replace(
        field(*obstacles, width=SIZE, height=SIZE, links=links),
        terrain=(TERRAIN[GRASS], TERRAIN[ROOF], TERRAIN[WATER]),
        tiles=tuple(tiles),
    )


def _on_edge(number: int, edge: Edge, kind: str, places: set[Position]) -> ObstacleData:
    if "door" in kind:
        here = Position(edge.x, edge.y, edge.level)
        before = here._replace(
            x=edge.x - (edge.axis == WEST_EDGE), y=edge.y - (edge.axis == NORTH_EDGE)
        )
        # A door needs a tile beside it to swing into. Without one, this is a wall.
        for space in (here, before):
            if space in places:
                closed = door(number, edge, is_open=kind == "open door")
                return replace(closed, hp=1, swings_into=space)
    height = {"high": HIGH, "low": LOW, "window": LOW, "fence": 0, "glass": 0}.get(kind, HIGH)
    if kind in {"glass", "window"}:
        return replace(pane(number, edge), height=height)
    return wall(number, edge, height, hp=1)


@st.composite
def _lands(draw: st.DrawFn) -> list[Tile]:
    """Make up to four levels, each above the one below it. A slope can reach up through one."""
    size = range(SIZE)
    # On steep ground, hardly any wall is ever in the way of a line. So only about one
    # map in three is steep. Another one has a few steps, and the third is level.
    steep = [0, 0, 0, 0, 2, 4, 8, -4, 1, 11]
    grounds = st.sampled_from(draw(st.sampled_from([steep, [0] * 9 + [2, 3, 4, -4], [0]])))
    under = [[draw(grounds) for _ in size] for _ in size]
    is_there = st.sampled_from(draw(st.sampled_from([[True], [True], [True, True, False]])))
    here = [[draw(is_there) for _ in size] for _ in size]
    # A map needs at least one tile.
    here[0][0] = True
    # One tile in six is a slope, or all of them where this is 0.
    slopes = draw(st.sampled_from([5, 5, 5, 0]))
    tiles: list[Tile] = []
    for level in range(draw(st.integers(1, 4))):
        if level:
            gap = draw(st.sampled_from([8, 8, 5, 12]))
            uneven = st.sampled_from([0, 0, 0, 0, 1, 2, 4])
            is_there = st.sampled_from([True, True, False])
            here = [[draw(is_there) for _ in size] for _ in size]
            # Half of the floors are nearly level. The others go up and down with what is below
            # them.
            base = max(map(max, under)) + 4 if draw(st.booleans()) else None
            under = [
                [(under[y][x] if base is None else base) + gap + draw(uneven) for x in size]
                for y in size
            ]
        for x, y in ((x, y) for y in size for x in size if here[y][x]):
            up, rise = 0, 0
            if draw(st.integers(0, slopes)) == 0:
                up, rise = draw(st.integers(0, 3)), draw(st.sampled_from([2, 4, 4, 12]))
            terrain = ROOF if level else draw(st.sampled_from([GRASS] * 9 + [WATER]))
            tiles.append(Tile(x, y, level, terrain, under[y][x], up, rise))
    return tiles
