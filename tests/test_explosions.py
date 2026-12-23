"""What explosions do to people behind glass. `slow_sight.py` is the witness for who is hit."""

from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import slow_sight
from helpers import battle, door, field, ground, pane, unit, wall
from landscapes import with_floors, with_hills
from test_sight import rough_maps
from xpired.battle import Battle, replay
from xpired.battle_map import BattleMap
from xpired.bots import HUNTER, Bot, play, view_for
from xpired.events import (
    Event,
    Grenade,
    GrenadeExploded,
    ObstacleDamaged,
    ThrowGrenade,
    UnitDamaged,
    UnitKilled,
    UnitSetup,
)
from xpired.explosions import GLASS_DAMAGE, blast_tiles, explosion_of, one_tile_farther
from xpired.games import Hit, choices_for
from xpired.map_data import (
    DIRECTIONS,
    EXPLOSIONS,
    HIGH,
    LOW,
    NORTH_EDGE,
    STOREY,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    distance_squared,
    edge_beside,
)
from xpired.scenario import new_battle
from xpired.terrain import generate
from xpired.weapons import FRAG, RIFLE

CENTER = ground(5, 5)


def window(obstacle_id: int, edge: Edge, hp: int = 6) -> ObstacleData:
    return replace(wall(obstacle_id, edge, LOW, hp, EXPLOSIONS), glass=True)


def front(kind: Callable[[int, Edge], ObstacleData], rows: range = range(12)) -> list[ObstacleData]:
    """Put glass between columns 5 and 6."""
    return [kind(row + 1, Edge(6, row, 0, WEST_EDGE)) for row in rows]


def soldier(x: int, y: int, unit_id: int = 1, **changes: int) -> UnitSetup:
    return unit(unit_id, "soldiers", ground(x, y), RIFLE, **changes)


def alien(x: int, y: int, unit_id: int = 2, **changes: int) -> UnitSetup:
    return unit(unit_id, "aliens", ground(x, y), RIFLE, **changes)


def losses(events: list[Event]) -> dict[int, tuple[int, int]]:
    """Return what everybody lost, and how much of it to glass."""
    hurt = [event for event in events if isinstance(event, UnitDamaged)]
    assert len(hurt) == len({event.unit for event in hurt})
    return {event.unit: (event.amount, event.glass) for event in hurt}


def explode(*obstacles: ObstacleData, at: Position = CENTER) -> set[Position]:
    """Return where glass flies when a grenade lands on a tile."""
    return explosion_of(BattleMap(field(*obstacles)), at, FRAG).glass


@pytest.mark.parametrize("kind", [pane, window])
def test_a_grenade_kills_only_behind_glass(kind: Callable[[int, Edge], ObstacleData]) -> None:
    fight = battle(
        field(*front(kind, range(5, 6))),
        soldier(0, 5),
        # Behind the glass, in the open, next to the glass but around its end, and too far away.
        *(alien(7, 5, 2), alien(3, 5, 3), alien(6, 6, 4), alien(5, 7, 5), alien(9, 5, 6)),
        # Out of the blast, but not of the glass.
        alien(8, 5, 7),
    )
    events = fight.submit(ThrowGrenade(1, CENTER))
    assert losses(events) == {2: (5, 2), 3: (3, 0), 4: (3, 0), 5: (3, 0), 7: (2, 2)}
    assert [fight.units[number].hp for number in range(2, 8)] == [0, 2, 2, 2, 5, 3]
    assert replay(fight.events).events == fight.events


def test_glass_hits_both_sides_and_whoever_threw_it() -> None:
    fight = battle(
        field(*front(pane)), soldier(8, 5), soldier(6, 5, 3), alien(7, 5), alien(0, 0, 4)
    )
    events = fight.submit(ThrowGrenade(1, CENTER))
    assert losses(events) == {1: (2, 2), 2: (5, 2), 3: (5, 2)}


def test_an_explosion_breaks_things_before_it_hurts_people() -> None:
    fight = battle(field(*front(pane)), soldier(1, 5), alien(7, 5), alien(3, 5, 3))
    kinds = [type(event) for event in fight.submit(ThrowGrenade(1, CENTER))]
    kept = (GrenadeExploded, ObstacleDamaged, UnitDamaged, UnitKilled)
    assert [kind for kind in kinds if kind in kept] == [
        GrenadeExploded,
        *[ObstacleDamaged] * 3,
        UnitDamaged,
        UnitKilled,
        UnitDamaged,
    ]


def test_more_panes_do_no_more_damage() -> None:
    second = [pane(20 + y, Edge(7, y, 0, WEST_EDGE)) for y in range(12)]
    fight = battle(field(*front(pane), *second), soldier(0, 5), alien(7, 5, hp=9))
    assert losses(fight.submit(ThrowGrenade(1, CENTER))) == {2: (5, GLASS_DAMAGE)}


def test_only_a_wall_that_is_still_standing_stops_glass() -> None:
    behind = Edge(7, 5, 0, WEST_EDGE)
    assert ground(7, 5) in explode(*front(pane), wall(20, behind, HIGH, 8, EXPLOSIONS))
    assert ground(7, 5) not in explode(*front(pane), wall(20, behind, HIGH, 9, EXPLOSIONS))
    assert ground(7, 5) not in explode(*front(pane), wall(20, behind, HIGH, 0, UNBREAKABLE))
    assert ground(7, 5) in explode(*front(pane), wall(20, behind, LOW, 0, UNBREAKABLE))
    # A wall on the same edge as the glass counts like any other.
    beside = Edge(6, 5, 0, WEST_EDGE)
    assert ground(7, 5) in explode(*front(pane), wall(20, beside, HIGH, 8, EXPLOSIONS))
    assert ground(7, 5) not in explode(*front(pane), wall(20, beside, HIGH, 9, EXPLOSIONS))


def test_glass_bursts_when_it_is_damaged_and_not_only_when_it_is_destroyed() -> None:
    edge = Edge(6, 5, 0, WEST_EDGE)
    assert ground(7, 5) in explode(window(1, edge, hp=99))
    assert not explode(replace(window(1, edge, hp=0), toughness=UNBREAKABLE))
    # Nothing beside the tiles that a grenade damages walls on breaks at all.
    assert not explode(*front(pane), at=ground(3, 5))


def test_the_glass_of_a_door_flies_only_while_it_is_closed() -> None:
    edge = Edge(6, 5, 0, WEST_EDGE)
    for is_open in (False, True):
        half_glass = replace(door(1, edge, LOW, is_open=is_open), glass=True)
        fight = battle(field(half_glass), soldier(1, 5), alien(7, 5))
        events = fight.submit(ThrowGrenade(1, CENTER))
        assert losses(events) == {2: (3, 0) if is_open else (5, 2)}
        # An explosion breaks an open door as well.
        assert ObstacleDamaged(1, 8, 0) in events


def test_glass_misses_whoever_it_can_reach_around_the_end_of_a_pane() -> None:
    # From one tile to the next one diagonally, through the corner where four edges meet.
    target = ground(6, 6)
    north, south = Edge(6, 5, 0, WEST_EDGE), Edge(6, 6, 0, WEST_EDGE)
    west, east = Edge(5, 6, 0, NORTH_EDGE), Edge(6, 6, 0, NORTH_EDGE)
    # One way goes past `north` and `east`, and the other past `west` and `south`.
    for one, other in ((north, west), (north, south), (east, west), (east, south)):
        for start, end in ((CENTER, target), (target, CENTER)):
            for first, second in ((one, other), (other, one)):
                assert end not in explode(pane(1, first), at=start)
                assert end in explode(pane(1, first), pane(2, second), at=start)
                stone = wall(2, second, HIGH, 0, UNBREAKABLE)
                assert end in explode(pane(1, first), stone, at=start)


def test_glass_reaches_less_than_a_storey_up_or_down() -> None:
    for height, reached in ((STOREY - 1, True), (STOREY, False), (1 - STOREY, True)):
        flat = field(*front(pane))
        rows = tuple(tuple(height if x > 6 else 0 for x in range(12)) for _ in range(12))
        data = replace(flat, levels=(replace(flat.levels[0], heights=rows), flat.levels[1]))
        # Up there, eyes are too high for the ground at the edge to be in the way.
        glass = explosion_of(BattleMap(data), CENTER, FRAG).glass
        assert ground(6, 5) in glass
        assert (ground(8, 5) in glass) == reached


def test_glass_flies_one_tile_farther_than_the_blast() -> None:
    assert [one_tile_farther(limit) for limit in (0, 1, 4, 9, 16)] == [1, 4, 9, 16, 25]
    for limit in range(200):
        farther = one_tile_farther(limit)
        assert farther <= (limit**0.5 + 1) ** 2 + 1e-9 < farther + 1
    big = replace(FRAG, blast=9)
    glass = explosion_of(BattleMap(field(*front(pane))), CENTER, big).glass
    assert ground(9, 5) in glass
    assert ground(10, 5) not in glass


# Bots and choices


def next_throw(fight: Battle) -> Position | None:
    order, _ = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
    return order.at if isinstance(order, ThrowGrenade) else None


def test_a_bot_throws_where_glass_kills() -> None:
    target = alien(7, 5)
    # With 5 health, a grenade at its feet does not kill it, and one in front of the glass does.
    assert next_throw(battle(field(), soldier(2, 5), target)) is None
    fight = battle(field(*front(pane)), soldier(2, 5), target)
    at = next_throw(fight)
    assert at is not None
    assert at.x < 6
    fight.submit(ThrowGrenade(1, at))
    assert not fight.units[2].alive


def test_a_bot_does_not_blow_glass_into_its_own_squad() -> None:
    # Whatever breaks the glass near the alien also blows it into the friend beside it.
    data = field(*front(pane, range(5, 6)))
    friend = soldier(8, 5, 3)
    throw = next_throw(battle(data, soldier(2, 5), alien(7, 5), friend))
    assert throw is None


@pytest.mark.parametrize("seed", [5, 55, 94, 149, 231, 274])
def test_choices_say_exactly_what_a_throw_does(seed: int) -> None:
    fight = Battle(new_battle(seed))
    bots = {side: Bot(fight.setup, side, HUNTER) for side in ("soldiers", "aliens")}
    glass = 0
    for _ in range(40):
        if fight.ended:
            break
        for thrower in fight.living(fight.active):
            if thrower.grenades and thrower.actions and fight.spotted[thrower.side]:
                known = {other.id for other in fight.living(thrower.side)}
                known |= fight.spotted[thrower.side]
                choices = choices_for(fight, thrower)
                flying = [throw for throw in choices.throws if throw.glass]
                for throw in (*choices.throws[::25], *flying[::10]):
                    trial = deepcopy(fight)
                    lost = losses(trial.submit(ThrowGrenade(thrower.id, throw.at)))
                    expected = {number: loss for number, loss in lost.items() if number in known}
                    assert {hit.unit: (hit.damage, hit.glass) for hit in throw.hits} == expected
                    glass += len(throw.glass)
        bots[fight.active].give_order(fight)
    assert glass


def test_choices_do_not_give_away_who_is_hidden() -> None:
    fight = battle(field(*front(pane)), soldier(2, 5, sight=4), alien(8, 5), alien(5, 7, 3))
    assert fight.spotted["soldiers"] == {3}
    hits = {throw.at: throw.hits for throw in choices_for(fight, fight.units[1]).throws}
    # The other alien would lose 2 to the glass, and nobody is told that.
    assert hits[CENTER] == (Hit(unit=3, damage=3, glass=0),)
    assert hits[ground(4, 5)] == (Hit(unit=1, damage=3, glass=0),)


# The witness


def agree(data: MapData, center: Position, grenade: Grenade) -> int:
    """Compare who is hit by glass with the witness, and return how many tiles that are."""
    before = BattleMap(data)
    explosion = explosion_of(before, center, grenade)
    beside = blast_tiles(before, center, grenade.wall_blast)
    damaged = {
        obstacle.id
        for obstacle in data.obstacles
        if obstacle.toughness <= EXPLOSIONS
        and any(
            edge_beside(tile, dx, dy) in before.edges_of[obstacle.id]
            for tile in beside
            for dx, dy in DIRECTIONS
        )
    }
    assert explosion.obstacles == sorted(damaged)
    left = [one for one in data.obstacles if one.id not in damaged or one.hp > grenade.wall_damage]
    after = BattleMap(replace(data, obstacles=tuple(left)))
    closed = damaged - before.open_doors
    panes = {number for number in closed if before.obstacles[number].glass}
    limit = one_tile_farther(grenade.blast)
    struck = {
        tile
        for tile in slow_sight.struck_by_glass(before, after, center, panes)
        if distance_squared(center, tile) <= limit
    }
    assert explosion.glass == struck
    # Working this out does not change what anybody sees now.
    assert before.sight.visible_from(center, 5) == BattleMap(data).sight.visible_from(center, 5)
    return len(struck)


@st.composite
def glassy_maps(draw: st.DrawFn) -> MapData:
    """Turn some walls of a rough map into windows, and make some of them tougher."""
    data = draw(rough_maps())
    return replace(
        data,
        obstacles=tuple(
            replace(
                one,
                glass=one.glass or (one.height == LOW and draw(st.booleans())),
                hp=draw(st.sampled_from([1, 1, 9])),
                toughness=draw(st.sampled_from([0, EXPLOSIONS, UNBREAKABLE])),
            )
            for one in data.obstacles
        ),
    )


@settings(deadline=None, max_examples=150)
@given(glassy_maps(), st.data())
def test_glass_hits_whom_the_witness_says(data: MapData, choices: st.DataObject) -> None:
    centers = sorted(BattleMap(data).tiles)
    for center in choices.draw(st.lists(st.sampled_from(centers), min_size=6, max_size=6)):
        agree(data, center, replace(FRAG, blast=choices.draw(st.sampled_from([2, 4, 6]))))


@pytest.mark.parametrize("seed", [55, 149, 231, 274])
def test_glass_agrees_with_the_witness_on_whole_maps(seed: int) -> None:
    flat = generate(seed).map
    for data in (flat, with_hills(flat), with_floors(flat), with_hills(with_floors(flat))):
        edges = [edge for one in data.obstacles if one.glass and (edge := one.edge)]
        tiles = BattleMap(data).tiles
        centers = [Position(edge.x, edge.y, edge.level) for edge in edges]
        centers = [center for center in centers if center in tiles]
        assert sum(agree(data, center, FRAG) for center in centers[:: len(centers) // 8 + 1]) > 0


def test_a_battle_with_much_glass_replays_exactly() -> None:
    fights = [play(new_battle(seed)) for seed in (103, 129, 222)]
    for fight in fights:
        assert any(isinstance(event, UnitDamaged) and event.glass for event in fight.events)
        assert replay(fight.events).events == fight.events


def test_a_side_learns_what_glass_did_to_those_it_knows() -> None:
    fight = battle(field(*front(pane)), soldier(2, 5), alien(7, 5, hp=9))
    fight.submit(ThrowGrenade(1, CENTER))
    for side in ("soldiers", "aliens"):
        assert UnitDamaged(2, 5, 4, 2) in fight.known[side]
