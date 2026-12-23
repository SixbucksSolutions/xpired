"""Hills, ditches, steps and cliffs: who gets across, who is in cover and who shoots down."""

from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise

import pytest

from helpers import battle, crate, door, field, ground, ladder, pane, unit, wall, with_tiles
from landscapes import with_floors, with_hills
from slow_sight import surface
from xpired.battle import IllegalOrderError, blast_tiles, shot_odds
from xpired.battle_map import BattleMap
from xpired.drawing import CREEK, DITCH, GRASS, LADDER_COST, WAYS, to_map, turn, turn_relief
from xpired.events import (
    EndTurn,
    Move,
    ObstacleDamaged,
    Overwatch,
    Shoot,
    ShotFired,
    Side,
    ThrowGrenade,
    UnitDamaged,
    UnitMoved,
)
from xpired.map_data import (
    DIAGONALS,
    DIRECTIONS,
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    POOR_COVER,
    WEST_EDGE,
    Edge,
    MapData,
    Position,
    Tile,
    edge_beside,
)
from xpired.places.countryside import HILLOCK
from xpired.rules import RULES
from xpired.terrain import Terrain, generate, problem_with
from xpired.weapons import AUTOCANNON, FRAG

STEP_COST, DIAGONAL_COST, VAULT_COST = RULES.step_cost, RULES.diagonal_cost, RULES.vault_cost


def land(relief: Sequence[str], marks: Sequence[str] = ()) -> BattleMap:
    return BattleMap(land_data(relief, marks))


def land_data(relief: Sequence[str], marks: Sequence[str] = ()) -> MapData:
    wide, tall = len(relief[0]), len(relief)
    blank = [" " * (2 * wide + 1)] * (2 * tall + 1)
    return to_map("Land", [GRASS * wide] * tall, marks or blank, relief=relief)


def at_height(*heights: int) -> BattleMap:
    """Lay out one row of level tiles."""
    data = field(width=len(heights), height=1)
    return BattleMap(with_tiles(data, lambda tile: tile._replace(height=heights[tile.x])))


@pytest.mark.parametrize(
    ("height", "cost"),
    [(0, STEP_COST), (2, STEP_COST), (3, VAULT_COST), (4, VAULT_COST), (5, None), (8, None)],
)
def test_the_height_of_a_step_decides_who_gets_across(height: int, cost: int | None) -> None:
    for heights in ((0, height), (height, 0), (0, -height), (-height, 0)):
        paths = at_height(*heights).paths
        assert paths.step_cost(ground(0, 0), ground(1, 0)) == cost
        assert paths.step_cost(ground(1, 0), ground(0, 0)) == cost


@pytest.mark.parametrize(
    ("height", "cover"),
    [(2, 0), (3, LOW_COVER), (4, LOW_COVER), (7, LOW_COVER), (8, HIGH_COVER), (12, HIGH_COVER)],
)
def test_the_height_of_a_step_decides_the_cover_below_it(height: int, cover: int) -> None:
    step = at_height(0, 0, height, height)
    assert step.cover(ground(1, 0), ground(3, 0)) == (cover, None)
    assert step.cover_around(ground(1, 0)) == (0, cover, 0, 0)
    # It is no help to whoever stands above it, or against somebody on the same side.
    assert step.cover(ground(2, 0), ground(0, 0)) == (0, None)
    assert step.cover(ground(1, 0), ground(0, 0)) == (0, None)
    assert step.cover_around(ground(2, 0)) == (0, 0, 0, 0)


def test_a_slope_is_the_easy_way_up() -> None:
    hill = land(["+++++", "+>>8+", "+++++"])
    way = [ground(x, 1) for x in range(4)]
    assert [hill.paths.step_cost(*pair) for pair in pairwise(way)] == [2, 2, 2]
    assert [hill.tiles[tile].middle for tile in way] == [0, 2, 6, 8]
    # Its lower half can also be climbed from the side, but its upper half is too high.
    assert hill.paths.step_cost(ground(1, 0), ground(1, 1)) == STEP_COST
    assert hill.paths.step_cost(ground(2, 0), ground(2, 1)) is None
    assert hill.paths.step_cost(ground(4, 1), ground(3, 1)) is None


def test_nobody_cuts_a_corner_across_a_step() -> None:
    for relief in (["4+", "++"], ["+4", "++"], ["++", "4+"], ["++", "+4"]):
        assert land(relief).paths.step_cost(ground(0, 0), ground(1, 1)) is None
        assert land(relief).paths.step_cost(ground(1, 0), ground(0, 1)) is None
    low = land(["2+", "++"])
    assert low.paths.step_cost(ground(0, 0), ground(1, 1)) == DIAGONAL_COST


def test_a_low_wall_on_a_step_is_too_high_to_climb() -> None:
    fence = ["     ", "  f  ", "     "]
    fenced = land(["4+"], fence)
    assert fenced.paths.step_cost(ground(0, 0), ground(1, 0)) is None
    assert fenced.paths.step_cost(ground(1, 0), ground(0, 0)) is None
    assert land(["2+"], fence).paths.step_cost(ground(0, 0), ground(1, 0)) == VAULT_COST
    # Without the fence it is only a step.
    fenced.damage(1, 2)
    assert fenced.paths.step_cost(ground(1, 0), ground(0, 0)) == VAULT_COST


def test_a_ladder_leads_up_a_cliff() -> None:
    data = replace(land_data(["+8"]), links=(ladder(ground(0, 0), ground(1, 0)),))
    assert BattleMap(data).paths.step_cost(ground(0, 0), ground(1, 0)) == LADDER_COST


def test_the_better_cover_counts_and_the_ground_wins_a_tie() -> None:
    low, high = ["     ", "  f  ", "     "], ["     ", "  |  ", "     "]
    below, above = ground(0, 0), ground(1, 0)
    assert land(["+4"], low).cover(below, above) == (LOW_COVER, None)
    assert land(["+4"], high).cover(below, above) == (HIGH_COVER, 1)
    assert land(["+8"], high).cover(below, above) == (HIGH_COVER, None)
    assert land(["+8"], low).cover(below, above) == (HIGH_COVER, None)
    # The fence still helps whoever stands above.
    assert land(["+4"], low).cover(above, below) == (LOW_COVER, 1)


def test_somebody_in_a_ditch_is_in_cover_and_can_still_fight() -> None:
    ditch = land(["+++++++", "+++-+++", "+++++++"])
    crouching = ground(3, 1)
    assert ditch.cover_around(crouching) == (LOW_COVER,) * 4
    assert ditch.sight.visible_from(crouching, 9) == ditch.floors


def test_whatever_stands_in_a_ditch_counts_only_with_what_sticks_out() -> None:
    log, container = (
        ["           ", "     l     ", "           "],
        ["           ", "     C     ", "           "],
    )
    ends, beside = (ground(0, 0), ground(4, 0)), ground(1, 0)
    level, ditch = "+++++", "++-++"
    # On level ground a log is low cover, and a container is high cover that nobody sees past.
    assert land([level], log).cover(beside, ends[1])[0] == LOW_COVER
    assert land([level], container).cover(beside, ends[1])[0] == HIGH_COVER
    assert not land([level], container).sight.can_see(*ends)
    # A log fills a ditch up to the rim, and a container sticks out as far as a low wall.
    assert land([ditch], log).cover(beside, ends[1]) == (0, None)
    assert land([ditch], container).cover(beside, ends[1]) == (LOW_COVER, 1)
    assert land([ditch], container).sight.can_see(*ends)
    # Somebody down there with it still gets all of its cover.
    assert land(["+--++"], container).cover(beside, ends[1]) == (HIGH_COVER, 1)


def test_only_a_storey_of_height_gives_the_bonus() -> None:
    shooter = unit(1, "soldiers", ground(0, 0))
    chances = [
        shot_odds(at_height(height, 0, 0, 0, 0, 0), shooter, ground(0, 0), ground(5, 0)).chance
        for height in (0, 4, 7, 8, 12, -8)
    ]
    assert chances == [70, 70, 70, 90, 90, 70]
    # From a slope down into a ditch it is 4 + 4, which makes up for the cover down there.
    slope = with_tiles(
        land_data(["+-+++++"]),
        lambda tile: tile._replace(up=1, rise=8) if tile.x == 6 else tile,
    )
    assert shot_odds(BattleMap(slope), shooter, ground(6, 0), ground(1, 0)).chance == 70


def test_the_number_of_a_level_says_nothing_about_its_height() -> None:
    low_roof = with_tiles(
        field(roof=(Position(0, 0, 1),)),
        lambda tile: tile._replace(height=4) if tile.level else tile,
    )
    shooter = unit(1, "soldiers", Position(0, 0, 1))
    assert shot_odds(BattleMap(low_roof), shooter, Position(0, 0, 1), ground(5, 0)).chance == 70


def test_a_grenade_does_not_reach_the_top_or_the_bottom_of_a_cliff() -> None:
    cliff = at_height(0, 0, 0, 7, 8)
    assert blast_tiles(cliff, ground(2, 0), 4) == {ground(x, 0) for x in range(4)}
    assert blast_tiles(cliff, ground(4, 0), 4) == {ground(3, 0), ground(4, 0)}
    data = land_data(["+++8+"])
    fight = battle(
        data,
        unit(1, "soldiers", ground(0, 0)),
        unit(2, "aliens", ground(2, 0)),
        unit(3, "aliens", ground(3, 0)),
    )
    fight.submit(ThrowGrenade(1, ground(2, 0)))
    assert fight.units[2].hp == 5 - FRAG.damage
    assert fight.units[3].hp == 5


def test_a_shot_that_hits_the_ground_damages_nothing() -> None:
    results: set[str] = set()
    for seed in range(40):
        fight = battle(
            land_data(["+++-+"]),
            unit(1, "soldiers", ground(0, 0), AUTOCANNON),
            unit(2, "aliens", ground(3, 0), hp=99),
            seed=seed,
        )
        events = fight.submit(Shoot(1, 2))
        results |= {event.result for event in events if isinstance(event, ShotFired)}
        assert not [event for event in events if isinstance(event, ObstacleDamaged)]
    assert "cover" in results


def test_slopes_in_a_relief_rise_evenly() -> None:
    assert land_data(["+>>8+"]).tiles == (
        Tile(0, 0, 0, GRASS, 0),
        Tile(1, 0, 0, GRASS, 0, up=1, rise=4),
        Tile(2, 0, 0, GRASS, 4, up=1, rise=4),
        Tile(3, 0, 0, GRASS, 8),
        Tile(4, 0, 0, GRASS, 0),
    )
    assert [tile.height for tile in land_data([f"{DITCH}>+"]).tiles] == [-4, -4, 0]


@pytest.mark.parametrize("row", ["+>+", "+<4", "+>3", "+>>>8", "+>v4", ">4", "4<", "+>"])
def test_a_slope_that_cannot_rise_evenly_is_an_error(row: str) -> None:
    with pytest.raises(ValueError, match="slope"):
        land_data([row])


@pytest.mark.parametrize("way", range(WAYS))
def test_turning_a_hill_changes_nothing_about_how_it_plays(way: int) -> None:
    border = "+" * (len(HILLOCK.relief[0]) + 2)
    relief = [border, *(f"+{row}+" for row in HILLOCK.relief), border]
    plain, turned = land(relief), land(turn_relief(relief, way))

    def summary(battle_map: BattleMap) -> list[tuple[int, list[int], list[int]]]:
        return sorted(
            (
                tile.middle,
                sorted(battle_map.cover_around(at)),
                sorted(cost for cost, _ in battle_map.paths.reach(at).values()),
            )
            for at, tile in battle_map.tiles.items()
        )

    assert summary(plain) == summary(turned)
    letters = "".join(relief).translate(str.maketrans("^>v<", "////"))
    flat = "".join(turn_relief(relief, way)).translate(str.maketrans("^>v<", "////"))
    assert sorted(letters) == sorted(flat)
    assert turn_relief(["+>4"], 1) == ["4<+"]
    assert turn_relief(["+>4"], 4) == ["+", "v", "4"]
    assert turn(["+>4"], 1) == ["4>+"]


def test_a_pit_without_a_way_out_is_a_problem() -> None:
    terrain = generate(1)
    assert problem_with(terrain) is None
    start = terrain.soldiers[0]
    pit = with_tiles(
        terrain.map,
        lambda tile: tile._replace(height=-8) if tile.position == start else tile,
    )
    trapped = Terrain(pit, terrain.soldiers, terrain.aliens)
    assert problem_with(trapped) == "part of the map cannot be reached"


def test_creeks_are_dips_without_banks() -> None:
    creeks = 0
    for seed in range(200):
        for tile in generate(seed).map.tiles:
            if tile.terrain == CREEK:
                creeks += 1
                assert tile.height == -4, seed
    assert creeks


def _rise(grid: BattleMap, a: Position, dx: int, dy: int) -> int | None:
    """Return how much higher the next tile is, or None if there is none."""
    b = Position(a.x + dx, a.y + dy, a.level)
    if b not in grid.tiles:
        return None
    return surface(grid.tiles[b], (-dx, -dy)) - surface(grid.tiles[a], (dx, dy))


def _is_easy(grid: BattleMap, a: Position, dx: int, dy: int) -> bool:
    step = _rise(grid, a, dx, dy)
    return step is not None and abs(step) <= 2 and edge_beside(a, dx, dy) not in grid.barriers


def _wall_cover(grid: BattleMap, tile: Position, dx: int, dy: int) -> int:
    barrier = grid.barriers.get(edge_beside(tile, dx, dy))
    covers = [0]
    for obstacle in (grid.obstacles[owner] for owner in barrier.owners) if barrier else ():
        depth = -(_rise(grid, tile, dx, dy) or 0) if obstacle.tiles else 0
        sticks_out = obstacle.height - depth
        most = HIGH_COVER if sticks_out >= 8 else LOW_COVER if sticks_out >= 3 else 0
        covers.append(min(obstacle.cover, most) if depth >= 3 else obstacle.cover)
    return max(covers)


def rough_maps() -> list[BattleMap]:
    return [BattleMap(with_floors(with_hills(generate(seed).map, seed))) for seed in range(6)]


def test_cover_follows_the_rules_on_rough_land() -> None:
    """Work out all cover again from the heights alone."""
    found: set[int] = set()
    for grid in rough_maps():
        for tile in grid.floors:
            for (dx, dy), cover in zip(DIRECTIONS, grid.cover_around(tile), strict=True):
                step = _rise(grid, tile, dx, dy) or 0
                ground_cover = HIGH_COVER if step >= 8 else LOW_COVER if step >= 3 else 0
                assert cover == max(_wall_cover(grid, tile, dx, dy), ground_cover)
                found.add(step)
    assert {step for step in found if step > 2}


def test_steps_follow_the_rules_on_rough_land() -> None:
    """Work out who gets across every edge and corner again from the heights alone."""
    for grid in rough_maps():
        for tile in filter(grid.standable, grid.floors):
            for dx, dy in DIRECTIONS:
                target = Position(tile.x + dx, tile.y + dy, tile.level)
                if grid.standable(target):
                    step = abs(_rise(grid, tile, dx, dy) or 0)
                    barrier = grid.barriers.get(edge_beside(tile, dx, dy))
                    gets_across = step <= 4 if barrier is None else barrier.crossable and step <= 2
                    cost = grid.paths.step_cost(tile, target)
                    assert (cost is not None) == gets_across
                    assert cost == grid.paths.step_cost(target, tile)
            for dx, dy in DIAGONALS:
                beside = Position(tile.x + dx, tile.y, tile.level)
                ahead = Position(tile.x, tile.y + dy, tile.level)
                target = Position(tile.x + dx, tile.y + dy, tile.level)
                if all(map(grid.standable, (beside, ahead, target))):
                    is_open = (
                        _is_easy(grid, tile, dx, 0)
                        and _is_easy(grid, tile, 0, dy)
                        and _is_easy(grid, beside, 0, dy)
                        and _is_easy(grid, ahead, dx, 0)
                    )
                    assert (grid.paths.step_cost(tile, target) is not None) == is_open


FOOT, TOP = ground(5, 6), Position(5, 5, 1)
ROOFTOP = tuple(Position(x, y, 1) for x in range(3, 8) for y in range(3, 6))


@pytest.mark.parametrize(
    ("start", "end", "chance", "cover"),
    # 70 percent of 70 - 10 for the fence + 20 for the height, and of 70 at the same height.
    [(TOP, FOOT, 56, POOR_COVER), (FOOT, TOP, 49, 0)],
)
def test_a_watcher_fires_once_after_a_climb_and_counts_from_its_end(
    start: Position, end: Position, chance: int, cover: int
) -> None:
    tower = Position(10, 6, 1)
    fence = replace(wall(1, Edge(6, 6, 0, WEST_EDGE), LOW), cover=POOR_COVER)
    house = field(fence, roof=(*ROOFTOP, tower), links=(ladder(FOOT, TOP),))
    fight = battle(house, unit(1, "soldiers", tower), unit(2, "aliens", start, hp=99))
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    assert 2 in fight.spotted["soldiers"]
    events = fight.submit(Move(2, (end,)))
    (shot,) = [event for event in events if isinstance(event, ShotFired)]
    assert events.index(UnitMoved(2, end)) < events.index(shot)
    assert (shot.chance, shot.cover) == (chance, cover)


@pytest.mark.parametrize("other", ["soldiers", "aliens"])
@pytest.mark.parametrize(("start", "end"), [(FOOT, TOP), (TOP, FOOT)])
def test_nobody_climbs_to_a_tile_where_somebody_stands(
    start: Position, end: Position, other: Side
) -> None:
    # The low wall around the roof hides the two from each other, except along the ladder.
    front = Edge(5, 6, 0, NORTH_EDGE)
    walls = (wall(1, front, HIGH), wall(2, front._replace(level=1), LOW))
    house = field(
        *walls,
        crate(3, 4, 6, LOW),
        crate(4, 6, 6, LOW),
        roof=ROOFTOP,
        links=(ladder(FOOT, TOP),),
    )
    fight = battle(
        house,
        unit(1, "soldiers", start),
        unit(2, other, end),
        unit(3, "aliens", ground(11, 11)),
    )
    before = list(fight.events)
    with pytest.raises(IllegalOrderError, match="Somebody is standing"):
        fight.submit(Move(1, (end,)))
    assert fight.events == before
    assert fight.units[1].actions == 2


@pytest.mark.parametrize(("shooter", "chance"), [(1, 70), (2, 90)])
def test_units_right_above_each_other_have_no_cover(shooter: int, chance: int) -> None:
    below, above = ground(5, 5), Position(5, 5, 1)
    edges = [edge_beside(tile, dx, dy) for tile in (below, above) for dx, dy in DIRECTIONS]
    walls = (wall(number, edge, HIGH) for number, edge in enumerate(edges, start=1))
    fight = battle(
        field(*walls, roof=(above,), links=(ladder(below, above),)),
        unit(1, "soldiers", below, aim=40, hp=99),
        unit(2, "aliens", above, aim=40, hp=99),
    )
    if shooter == 2:
        fight.submit(EndTurn())
    events = fight.submit(Shoot(shooter, 3 - shooter))
    (shot,) = [event for event in events if isinstance(event, ShotFired)]
    # A rifle gets 6 for each of the 5 tiles that the target is closer than 5.
    assert (shot.chance, shot.cover, shot.flanked) == (chance, 0, True)


@pytest.mark.parametrize("level", [0, 1])
def test_a_grenade_does_nothing_on_another_floor(level: int) -> None:
    # The roof is a little lower than usual, so only the floor keeps the blast away.
    roof = tuple(Position(x, y, 1) for x in range(4, 12) for y in range(3, 8))
    things = [
        thing
        for on, first in ((0, 1), (1, 11))
        for thing in (
            wall(first, Edge(6, 5, on, WEST_EDGE), LOW),
            pane(first + 1, Edge(6, 5, on, NORTH_EDGE)),
            door(first + 2, Edge(6, 6, on, NORTH_EDGE)),
        )
    ]
    house = with_tiles(field(*things, roof=roof), lambda tile: tile._replace(height=7 * tile.level))
    fight = battle(
        house,
        unit(1, "soldiers", Position(10, 5, level)),
        unit(2, "aliens", ground(6, 5)),
        unit(3, "aliens", Position(6, 5, 1)),
    )
    events = fight.submit(ThrowGrenade(1, Position(6, 5, level)))
    hurt = [event.unit for event in events if isinstance(event, UnitDamaged)]
    broken = [event.obstacle for event in events if isinstance(event, ObstacleDamaged)]
    assert hurt == [2 + level]
    assert broken == [each + 10 * level for each in (1, 2, 3)]
