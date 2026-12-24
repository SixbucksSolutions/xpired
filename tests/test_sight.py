"""Who sees whom. The rules are in docs/rules.md, and `slow_sight.py` is the witness for them."""

import json
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import slow_sight
from helpers import crate, field, ground, ladder, pane, wall, with_tiles
from landscapes import with_floors, with_hills
from test_rules import OTHER
from xpired import codec
from xpired.battle_map import BattleMap
from xpired.drawing import GRASS, ROOF
from xpired.map_data import (
    HIGH,
    LOW,
    NORTH_EDGE,
    STOREY,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    Tile,
    distance_squared,
    edge_beside,
)
from xpired.rules import RULES
from xpired.terrain import generate

SIZE = 7
SEE_THROUGH = 0
EAST = 1
SOUTH = 2
tiles = st.builds(Position, st.integers(0, SIZE - 1), st.integers(0, SIZE - 1), st.integers(0, 1))
edges = st.builds(
    Edge,
    st.integers(0, SIZE),
    st.integers(0, SIZE),
    st.integers(0, 1),
    st.sampled_from([WEST_EDGE, NORTH_EDGE]),
)
walls = st.lists(st.tuples(edges, st.sampled_from([LOW, HIGH])), max_size=30)
roofs = st.sets(st.tuples(st.integers(0, SIZE - 1), st.integers(0, SIZE - 1)))


def test_open_ground_is_visible_in_every_direction() -> None:
    open_field = BattleMap(field())
    assert all(open_field.sight.can_see(ground(5, 5), tile) for tile in open_field.floors)


def test_high_wall_blocks_sight_and_low_wall_does_not() -> None:
    row = [Edge(5, y, 0, WEST_EDGE) for y in range(12)]
    high = BattleMap(field(*(wall(i, edge, HIGH) for i, edge in enumerate(row))))
    low = BattleMap(field(*(wall(i, edge, LOW) for i, edge in enumerate(row))))
    assert not high.sight.can_see(ground(2, 5), ground(8, 5))
    assert low.sight.can_see(ground(2, 5), ground(8, 5))


def test_units_at_the_two_ends_of_a_ladder_see_each_other() -> None:
    foot, top = ground(5, 6), Position(5, 5, 1)
    roof = tuple(Position(x, y, 1) for x in range(3, 8) for y in range(3, 6))
    # A low wall around the roof hides them from each other, and there is no room to lean.
    front = Edge(5, 6, 0, NORTH_EDGE)
    walls = (wall(1, front, HIGH), wall(2, front._replace(level=1), LOW))
    house = field(*walls, crate(3, 4, 6, LOW), crate(4, 6, 6, LOW), roof=roof)
    for links in ((), (ladder(foot, top),)):
        battle_map = BattleMap(replace(house, links=links))
        assert battle_map.sight.can_see(foot, top) == bool(links)
        assert (top in battle_map.sight.visible_from(foot, 9)) == bool(links)
        assert (foot in battle_map.sight.visible_from(top, 9)) == bool(links)
        # Only those two, and not the tiles beside them.
        assert not battle_map.sight.can_see(foot, Position(5, 4, 1))


def test_unit_can_lean_around_the_end_of_a_high_wall() -> None:
    battle_map = BattleMap(field(crate(1, 5, 5, HIGH)))
    assert battle_map.sight.can_see(ground(4, 5), ground(9, 5))
    assert not battle_map.sight.can_see(ground(3, 5), ground(9, 5))
    line = battle_map.sight.sight_line(ground(4, 5), ground(9, 5))
    assert line is not None
    assert line == (ground(4, 4), ground(9, 5)) or line == (ground(4, 6), ground(9, 5))
    assert battle_map.sight.sight_line(ground(9, 5), ground(4, 5)) == (line[1], line[0])


def test_floor_above_blocks_sight() -> None:
    roof = tuple(Position(x, y, 1) for x in range(4, 8) for y in range(4, 8))
    battle_map = BattleMap(field(roof=roof))
    assert not battle_map.sight.can_see(ground(5, 5), Position(5, 5, 1))
    assert battle_map.sight.can_see(ground(0, 5), Position(4, 5, 1))


@given(walls, roofs, tiles, tiles)
def test_sight_is_mutual(
    wall_list: list[tuple[Edge, int]], roof: set[tuple[int, int]], a: Position, b: Position
) -> None:
    obstacles = [wall(i, edge, height) for i, (edge, height) in enumerate(wall_list)]
    upstairs = tuple(Position(x, y, 1) for x, y in sorted(roof))
    data = field(*obstacles, width=SIZE, height=SIZE, roof=upstairs)
    # A new map for each direction, so a remembered answer cannot hide a difference.
    assert BattleMap(data).sight.can_see(a, b) == BattleMap(data).sight.can_see(b, a)


@given(walls, roofs, st.lists(st.integers(0, 29), max_size=8, unique=True))
def test_remembered_sight_is_right_after_walls_are_destroyed(
    placed: list[tuple[Edge, int]], roof: set[tuple[int, int]], targets: list[int]
) -> None:
    obstacles = [wall(i, edge, height, hp=1) for i, (edge, height) in enumerate(placed)]
    data = field(
        *obstacles,
        width=SIZE,
        height=SIZE,
        roof=tuple(Position(x, y, 1) for x, y in sorted(roof)),
    )
    worn = BattleMap(data)
    corners = [ground(x, y) for x in (0, 3, 6) for y in (0, 3, 6)]
    for target in [t for t in targets if t < len(placed)]:
        # Ask first, so that there are old answers to get wrong.
        for corner in corners:
            worn.sight.visible_from(corner, SIZE)
        worn.damage(target, 1)
    left = [o for o in obstacles if o.id in worn.obstacles]
    fresh = BattleMap(replace(data, obstacles=tuple(left)))
    for corner in corners:
        assert worn.sight.visible_from(corner, SIZE) == fresh.sight.visible_from(corner, SIZE)
        for tile in fresh.floors:
            assert worn.sight.sight_line(corner, tile) == fresh.sight.sight_line(corner, tile)


# These maps have buildings, stairs and slopes.
@pytest.mark.parametrize("seed", [1, 3, 5, 13])
def test_everything_in_view_has_a_line_of_sight(seed: int) -> None:
    # What a unit sees and who can shoot whom are worked out in two different ways.
    battle_map = BattleMap(generate(seed).map)
    for destroyed in (0, 20):
        for obstacle in list(battle_map.obstacles)[:destroyed]:
            battle_map.damage(obstacle, 99)
        for tile in sorted(battle_map.floors)[:: 60 + seed]:
            near = [other for other in battle_map.tiles if distance_squared(tile, other) <= 81]
            lines = {other for other in near if battle_map.sight.can_see(tile, other)}
            assert battle_map.sight.visible_from(tile, 9) == lines


def land(
    heights: list[int],
    *obstacles: ObstacleData,
    floor: dict[int, int] | None = None,
    ramps: dict[tuple[int, int], int] | None = None,
) -> BattleMap:
    """Build a map that looks the same in every row: ground, and maybe a floor above it.

    The floor has a height for every column where there is one. The ramps say how much a column
    of a level rises to the east.
    """
    surfaces = [
        *((x, 0, GRASS, height) for x, height in enumerate(heights)),
        *((x, 1, ROOF, height) for x, height in (floor or {}).items()),
    ]
    tiles = tuple(
        Tile(x, y, level, letter, height, EAST, (ramps or {}).get((x, level), 0))
        for x, level, letter, height in surfaces
        for y in range(SIZE)
    )
    return BattleMap(replace(field(*obstacles, width=len(heights), height=SIZE), tiles=tiles))


def saved_map(name: str) -> tuple[MapData, list[tuple[Position, Position]]]:
    """Read a map on which the two engines disagreed, and the lines that it was about."""
    file = Path(__file__).parent.parent / "engine" / "tests" / "saved" / f"{name}.json"
    load, ask = json.loads(file.read_text(encoding="utf-8"))["questions"]
    data = codec.decode(MapData, load["map"])
    return data, [(Position(*a), Position(*b)) for a, b in ask["pairs"]]


def upstairs(x: int, y: int) -> Position:
    return Position(x, y, 1)


def test_hill_hides_what_is_behind_it() -> None:
    a, b = ground(1, 3), ground(8, 3)
    # Eyes are 6 high, and touching the top does not block.
    assert land([0, 0, 0, 0, 6, 6, 0, 0, 0, 0]).sight.can_see(a, b)
    assert not land([0, 0, 0, 0, 7, 7, 0, 0, 0, 0]).sight.can_see(a, b)
    # Somebody on the hill sees both.
    hill = land([0, 0, 0, 0, 7, 7, 0, 0, 0, 0])
    assert hill.sight.can_see(ground(4, 3), a)
    assert hill.sight.can_see(ground(5, 3), b)


def test_nobody_sees_who_is_right_below_a_cliff() -> None:
    cliff = land([16, 16, 16, 16, 0, 0, 0, 0, 0, 0, 0, 0])
    assert not cliff.sight.can_see(ground(3, 3), ground(4, 3))
    assert not cliff.sight.can_see(ground(2, 3), ground(5, 3))
    # At 11, the line is still 22 - 16 / 16 = 21 high where the cliff ends.
    assert cliff.sight.can_see(ground(3, 3), ground(11, 3))


def test_unit_in_a_ditch_sees_over_its_edge() -> None:
    shallow = land([4, 4, 4, 0, 4, 4, 4, 4, 4, 4])
    assert shallow.sight.visible_from(ground(3, 3), 9) == shallow.floors
    deep = land([8, 8, 8, 0, 8, 8, 8, 8, 8, 8])
    assert not deep.sight.can_see(ground(3, 3), ground(9, 3))


def test_stairwell_connects_two_floors_only_through_the_hole() -> None:
    house = land([0] * 12, floor={x: 8 for x in range(12) if x != 5})
    # On the way up from 6 to 14, a line goes through 8 after a quarter of the way.
    assert house.sight.can_see(ground(4, 3), upstairs(8, 3))
    assert not house.sight.can_see(ground(3, 3), upstairs(8, 3))
    assert not house.sight.can_see(ground(6, 3), upstairs(9, 3))
    assert not house.sight.can_see(ground(3, 3), upstairs(3, 3))
    seen = house.sight.visible_from(ground(0, 3), 12)
    assert all(at.level == 0 for at in seen)


def test_line_passes_freely_above_and_below_a_floor() -> None:
    a, b = ground(1, 3), ground(8, 3)
    for height in (5, 7):
        # Both have their eyes at 6.
        assert land([0] * 10, floor={4: height}).sight.can_see(a, b)
    # From a hill 8 high down to the ground, the line is between 10 and 11.1 high above tile 4.
    hill = [8, 8, 0, 0, 0, 0, 0, 0, 0, 0]
    assert land(hill, floor={4: 9}).sight.can_see(ground(1, 3), b)
    assert land(hill, floor={4: 12}).sight.can_see(ground(1, 3), b)
    assert not land(hill, floor={4: 11}).sight.can_see(ground(1, 3), b)


def test_sloping_floor_blocks_a_line_that_goes_through_it() -> None:
    a, b = ground(1, 3), ground(8, 3)
    ramps = {(4, 1): 4}
    # Both have their eyes at 10. The floor is 8 high in the west and 12 in the east.
    level = [4] * 10
    assert not land(level, floor={4: 8}, ramps=ramps).sight.can_see(a, b)
    assert land(level, floor={4: 10}, ramps=ramps).sight.can_see(a, b)
    assert land(level, floor={4: 6}, ramps=ramps).sight.can_see(a, b)


def test_slope_blocks_with_its_high_side() -> None:
    a, b = ground(1, 3), ground(8, 3)
    for rise, seen in ((6, True), (8, False)):
        assert land([0] * 10, ramps={(4, 0): rise}).sight.can_see(a, b) is seen


@pytest.mark.parametrize("ways", list(product((EAST, SOUTH), repeat=2)))
@pytest.mark.parametrize(("second", "seen"), [(7, True), (8, False), (9, False)])
def test_nobody_sees_into_a_slope_right_where_another_one_ends(
    ways: tuple[int, int], second: int, *, seen: bool
) -> None:
    # The line rises from 6 to 10. It leaves the first slope at a corner that is 8 high, exactly
    # where the line is. At the end of the second slope, it is at 9.3.
    a, b = ground(0, 0), ground(3, 3)
    heights = {b: (4, 0, 0), ground(1, 1): (6, ways[0], 2), ground(2, 2): (second, ways[1], 2)}
    data = with_tiles(
        field(width=4, height=4),
        lambda tile: Tile(*tile[:4], *heights.get(tile.position, (0, 0, 0))),
    )
    battle_map = BattleMap(data)
    assert slow_sight.sees(battle_map, a, b) is seen
    assert battle_map.sight.can_see(a, b) is seen
    assert (b in battle_map.sight.visible_from(a, 9)) is seen
    assert (a in battle_map.sight.visible_from(b, 9)) is seen


def test_nobody_sees_out_of_a_slope_right_where_another_one_begins() -> None:
    # The Rust engine found this map. Its line is under the high corner of the first slope.
    data, lines = saved_map("line-between-two-slopes")
    battle_map = BattleMap(data)
    for a, b in lines:
        assert not battle_map.sight.can_see(a, b)
        assert b not in battle_map.sight.visible_from(a, 11)
        assert not slow_sight.sees(battle_map, a, b)


def test_wall_stands_on_the_higher_side() -> None:
    a, b = ground(4, 3), ground(9, 3)
    terrace = [0, 0, 0, 0, 0, 4, 4, 4, 4, 4]
    row = [Edge(5, y, 0, WEST_EDGE) for y in range(SIZE)]

    def seen(height: int) -> bool:
        fences = (wall(i, edge, height) for i, edge in enumerate(row))
        return land(terrace, *fences).sight.can_see(a, b)

    # The line is 6.4 high there. The wall goes from 4 to 8.
    assert seen(SEE_THROUGH)
    assert not seen(LOW)


def shattered(a: Position, b: Position, *obstacles: ObstacleData) -> tuple[int, ...]:
    return BattleMap(field(*obstacles)).sight.shattered_by(a, b)


def test_a_shot_shatters_all_glass_on_its_way_in_the_order_it_gets_there() -> None:
    glass = [pane(i, Edge(x, 5, 0, WEST_EDGE)) for i, x in enumerate((8, 4, 6, 10), start=1)]
    fence = wall(5, Edge(5, 5, 0, WEST_EDGE), SEE_THROUGH)
    aside = pane(6, Edge(5, 5, 0, NORTH_EDGE))
    assert shattered(ground(2, 5), ground(8, 5), *glass, fence, aside) == (2, 3, 1)
    assert shattered(ground(8, 5), ground(2, 5), *glass, fence, aside) == (1, 3, 2)


def test_a_shot_through_a_corner_shatters_only_glass_it_cannot_get_around() -> None:
    # From one tile to the next one diagonally, through the corner where four edges meet.
    a, b = ground(4, 4), ground(5, 5)
    north, south = Edge(5, 4, 0, WEST_EDGE), Edge(5, 5, 0, WEST_EDGE)
    west, east = Edge(4, 5, 0, NORTH_EDGE), Edge(5, 5, 0, NORTH_EDGE)
    # One way goes past `north` and `east`, and the other past `west` and `south`.
    for one, other in ((north, west), (north, south), (east, west), (east, south)):
        for start, end in ((a, b), (b, a)):
            assert shattered(start, end, pane(1, one)) == ()
            assert shattered(start, end, pane(1, one), pane(2, other)) == (1, 2)
            assert shattered(start, end, pane(1, one), wall(2, other, HIGH)) == (1,)
    assert shattered(a, b, pane(1, north), pane(2, east)) == ()
    assert shattered(a, b, wall(1, north, HIGH), pane(2, east), pane(3, west)) == (3,)


def test_a_shot_shatters_only_glass_at_its_own_height() -> None:
    below, above = pane(1, Edge(5, 3, 0, WEST_EDGE)), pane(2, Edge(5, 3, 1, WEST_EDGE))
    house = land([0] * 10, below, above, floor=dict.fromkeys(range(5), 8))
    assert house.sight.shattered_by(ground(1, 3), ground(8, 3)) == (1,)
    # This line is 13 high where the glass is, and the lower glass ends at 8.
    assert house.sight.shattered_by(upstairs(4, 3), ground(8, 3)) == (2,)
    # At the bottom of a pit, glass goes from -12 to -4. Eyes beside the pit are at 6.
    pit = land([0, 0, 0, -12, -12, -12, -12, 0, 0, 0], below)
    assert pit.sight.shattered_by(ground(2, 3), ground(7, 3)) == ()
    assert pit.sight.shattered_by(ground(3, 3), ground(6, 3)) == (1,)


@pytest.mark.parametrize(("height", "leans"), [(2, True), (3, False), (-2, True), (-3, False)])
def test_unit_leans_only_where_it_could_walk(height: int, *, leans: bool) -> None:
    flat = field(crate(1, 5, 3, HIGH), width=12, height=SIZE)
    data = with_tiles(
        flat, lambda tile: tile._replace(height=height if tile.x == 4 and tile.y != 3 else 0)
    )
    assert BattleMap(data).sight.can_see(ground(4, 3), ground(9, 3)) is leans


def test_flat_map_does_not_depend_on_its_height() -> None:
    data = generate(19).map
    assert {tile.height for tile in data.tiles if not tile.level} == {0}
    raised = with_tiles(data, lambda tile: tile._replace(height=tile.height + 5))
    low, high = BattleMap(data), BattleMap(raised)
    for tile in sorted(low.floors)[::40]:
        assert low.sight.visible_from(tile, 11) == high.sight.visible_from(tile, 11)


@st.composite
def rough_maps(draw: st.DrawFn) -> MapData:
    """Make small maps with steep ground, slopes, up to three floors above it and walls."""
    size = range(SIZE)
    grounds = st.sampled_from([0, 0, 0, 0, 2, 4, 8, -4, 1, 11])
    under = [[draw(grounds) for _ in size] for _ in size]
    here = [[True for _ in size] for _ in size]
    tiles: list[Tile] = []
    number = draw(st.integers(1, 4))
    for level in range(number):
        if level:
            # A floor is above whatever is below it, even where that slopes.
            gap = draw(st.sampled_from([8, 8, 5, 12]))
            uneven = st.sampled_from([0, 0, 0, 0, 1, 2, 4])
            chance = st.sampled_from([True, True, False])
            here = [[draw(chance) for _ in size] for _ in size]
            base = max(map(max, under)) + 4 if draw(st.booleans()) else None
            under = [
                [(under[y][x] if base is None else base) + gap + draw(uneven) for x in size]
                for y in size
            ]
        for x, y in ((x, y) for y in size for x in size if here[y][x]):
            up, rise = 0, 0
            if draw(st.integers(0, 5)) == 0:
                up, rise = draw(st.integers(0, 3)), draw(st.sampled_from([2, 4]))
            tiles.append(Tile(x, y, level, ROOF if level else GRASS, under[y][x], up, rise))
    anywhere = st.builds(
        Edge,
        st.integers(0, SIZE),
        st.integers(0, SIZE),
        st.integers(0, number - 1),
        st.sampled_from([WEST_EDGE, NORTH_EDGE]),
    )
    some_walls = st.lists(
        st.tuples(anywhere, st.sampled_from([SEE_THROUGH, LOW, HIGH])), max_size=20
    )
    return replace(
        field(
            *(
                wall(i, edge, height, hp=1) if height else pane(i, edge)
                for i, (edge, height) in enumerate(draw(some_walls))
            ),
            width=SIZE,
            height=SIZE,
        ),
        tiles=tuple(tiles),
    )


@settings(deadline=None, max_examples=50)
@given(rough_maps(), st.data())
def test_fast_way_agrees_with_the_witness(data: MapData, choices: st.DataObject) -> None:
    battle_map = BattleMap(data, choices.draw(st.sampled_from([RULES, OTHER])))
    tile = choices.draw(st.sampled_from(sorted(battle_map.floors)))
    for _ in range(2):
        seen = battle_map.sight.visible_from(tile, 5)
        for other in battle_map.floors:
            sees = slow_sight.sees(battle_map, tile, other)
            assert battle_map.sight.can_see(tile, other) == sees
            assert (other in seen) == (sees and distance_squared(tile, other) <= 25)
            lines = battle_map.sight.sight_lines(tile, other)
            assert len(lines) == len(set(lines))
            assert set(lines) == slow_sight.lines(battle_map, tile, other)
            is_clear = battle_map.sight.clear_arc(tile, other)
            assert is_clear == slow_sight.clear(battle_map, tile, other, arc=True)
            assert is_clear == battle_map.sight.clear_arc(other, tile)
            if is_clear:
                broken = slow_sight.shattered(battle_map, tile, other, arc=True)
                in_order = [pane for panes in broken for pane in sorted(panes)]
                found = battle_map.sight.shattered_by(tile, other, in_an_arc=True)
                assert list(found) == in_order
            for line in lines:
                broken = slow_sight.shattered(battle_map, *line)
                in_order = [pane for panes in broken for pane in sorted(panes)]
                assert list(battle_map.sight.shattered_by(*line)) == in_order
        # Then once more with fewer walls, while there are old answers to get wrong.
        for obstacle in list(battle_map.obstacles)[::2]:
            battle_map.damage(obstacle, 1)


# These maps have buildings, stairs and slopes.
@pytest.mark.parametrize("seed", [1, 3, 5, 13])
def test_whole_maps_agree_with_the_witness(seed: int) -> None:
    flat = generate(seed).map
    for data in (flat, with_hills(flat), with_floors(flat), with_hills(with_floors(flat))):
        battle_map = BattleMap(data)
        for destroyed in (0, 20):
            for obstacle in list(battle_map.obstacles)[:destroyed]:
                battle_map.damage(obstacle, 99)
            for tile in sorted(battle_map.floors)[:: 240 + seed]:
                near = {at for at in battle_map.tiles if distance_squared(tile, at) <= 81}
                sees = {at for at in near if slow_sight.sees(battle_map, tile, at)}
                assert battle_map.sight.visible_from(tile, 9) == sees
                assert {at for at in near if battle_map.sight.can_see(tile, at)} == sees


def test_a_line_between_two_slopes_on_a_whole_map_agrees_with_the_witness() -> None:
    # On these hills, a line from here gets to a corner between two slopes at exactly their height.
    # Hardly any map has such a line, so this one is saved.
    file = Path(__file__).with_name("hills_with_slopes.json")
    battle_map = BattleMap(codec.decode(MapData, json.loads(file.read_text(encoding="utf-8"))))
    tile = ground(9, 7)
    near = {at for at in battle_map.tiles if distance_squared(tile, at) <= 121}
    sees = {at for at in near if slow_sight.sees(battle_map, tile, at)}
    assert battle_map.sight.visible_from(tile, 11) == sees
    assert ground(0, 13) not in sees


@pytest.mark.parametrize("apart", [0, 1, 2])
@pytest.mark.parametrize("floors", [(1,), (1, 2), (2,)])
def test_people_on_different_floors_do_not_see_each_other(
    floors: tuple[int, ...], apart: int
) -> None:
    data = field()
    above = (
        tile._replace(level=level, terrain=ROOF, height=STOREY * level)
        for level in floors
        for tile in data.tiles
    )
    battle_map = BattleMap(replace(data, tiles=(*data.tiles, *above)))
    below, top = ground(5, 5), Position(5 + apart, 5, floors[-1])
    assert not battle_map.sight.can_see(below, top)
    assert top not in battle_map.sight.visible_from(below, 9)
    assert below not in battle_map.sight.visible_from(top, 9)


def test_every_step_leads_to_a_tile_in_view_except_through_a_closed_door() -> None:
    steps: Counter[str] = Counter()
    # Together, these maps have every kind of step.
    for seed in (3, 5):
        flat = generate(seed).map
        for data in (flat, with_floors(flat)):
            battle_map = BattleMap(data)
            for tile in filter(battle_map.standable, battle_map.floors):
                seen = battle_map.sight.visible_from(tile, 9)
                for target, _ in battle_map.paths.neighbors(tile):
                    if battle_map.closed_doors_between(tile, target):
                        continue
                    assert target in seen, (seed, tile, target)
                    dx, dy = target.x - tile.x, target.y - tile.y
                    if target.level != tile.level:
                        steps["link"] += 1
                    elif dx and dy:
                        steps["diagonal"] += 1
                    elif edge_beside(tile, dx, dy) in battle_map.barriers:
                        steps["over a wall"] += 1
                    elif edge_beside(tile, dx, dy) in battle_map.steps:
                        steps["up or down"] += 1
                    else:
                        steps["straight"] += 1
    assert len(steps) == 5
