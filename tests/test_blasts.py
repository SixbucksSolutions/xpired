"""Who gets hurt by an explosion, and who is protected."""

from dataclasses import replace

import pytest

from helpers import battle, crate, door, field, ground, pane, unit, wall, with_tiles
from houses import HOUSE
from scenes import FOOT, LOWER, TOP, around, at
from xpired.battle import blast_tiles, hurt_by, obstacles_in_blast
from xpired.battle_map import BattleMap
from xpired.bots import HUNTER, Bot, view_for
from xpired.dice import Dice
from xpired.events import ObstacleDamaged, ThrowGrenade, UnitDamaged
from xpired.map_data import (
    DIRECTIONS,
    EXPLOSIONS,
    HIGH,
    LOW,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
    edge_beside,
)
from xpired.scenario import new_battle
from xpired.weapons import FRAG

CENTER, BESIDE = ground(5, 5), ground(6, 5)
BETWEEN = Edge(6, 5, 0, WEST_EDGE)


def is_hurt(*obstacles: ObstacleData, victim: Position = BESIDE) -> bool:
    """Say whether a grenade hurts somebody, and check that `hurt_by` said so before."""
    fight = battle(field(*obstacles), unit(1, "soldiers", ground(1, 5)), unit(2, "aliens", victim))
    expected = hurt_by(fight.map, CENTER, FRAG, [victim])
    events = fight.submit(ThrowGrenade(1, CENTER))
    hurt = any(isinstance(event, UnitDamaged) for event in events)
    assert hurt == (victim in expected)
    return hurt


@pytest.mark.parametrize(
    ("obstacle", "hurt"),
    [
        (wall(1, BETWEEN, HIGH, hp=FRAG.wall_damage + 1), False),
        (wall(1, BETWEEN, HIGH, hp=0, toughness=UNBREAKABLE), False),
        (door(1, BETWEEN, toughness=UNBREAKABLE), False),
        # These break first and protect nobody.
        (wall(1, BETWEEN, HIGH, hp=FRAG.wall_damage, toughness=EXPLOSIONS), True),
        (door(1, BETWEEN, toughness=EXPLOSIONS), True),
        # Glass and low walls do not protect, whatever is left of them.
        (wall(1, BETWEEN, LOW, hp=99), True),
        (pane(1, BETWEEN, hp=99), True),
        (door(1, BETWEEN, toughness=UNBREAKABLE, is_open=True), True),
    ],
)
def test_only_what_still_stands_and_is_high_protects(obstacle: ObstacleData, *, hurt: bool) -> None:
    assert is_hurt(obstacle) == hurt


def test_a_container_protects_who_is_behind_it() -> None:
    behind = ground(7, 5)
    assert is_hurt(victim=behind)
    assert is_hurt(crate(1, 6, 5, HIGH), victim=behind)
    assert not is_hurt(crate(1, 6, 5, HIGH, hp=99), victim=behind)
    assert is_hurt(crate(1, 6, 5, LOW, hp=99), victim=behind)


def test_a_wall_that_breaks_protects_nobody_whatever_its_place_in_the_order() -> None:
    first, second = BETWEEN, Edge(7, 5, 0, WEST_EDGE)
    victim = ground(7, 5)
    for one, other in ((1, 2), (2, 1)):
        weak = wall(one, first, HIGH, hp=1)
        assert is_hurt(weak, wall(other, second, HIGH, hp=1), victim=victim)
        assert not is_hurt(weak, wall(other, second, HIGH, hp=99), victim=victim)


def test_nobody_leans_into_a_blast() -> None:
    # Somebody behind this wall can look around it and see the middle of the blast.
    behind = ground(7, 5)
    battle_map = BattleMap(field(wall(1, Edge(7, 5, 0, WEST_EDGE), HIGH, hp=99)))
    assert battle_map.sight.can_see(CENTER, behind)
    assert behind not in blast_tiles(battle_map, CENTER, FRAG.blast)


def test_whoever_stands_on_the_tile_is_always_hurt() -> None:
    walls = [
        wall(number, edge_beside(CENTER, *side), HIGH, hp=99)
        for number, side in enumerate(DIRECTIONS)
    ]
    fight = BattleMap(field(*walls))
    assert blast_tiles(fight, CENTER, FRAG.blast) == {CENTER}


def test_obstacles_take_damage_in_the_order_of_their_ids() -> None:
    edges = [edge_beside(CENTER, *side) for side in DIRECTIONS]
    walls = [wall(number, edge, LOW) for number, edge in zip((7, 3, 9, 1), edges, strict=True)]
    fight = battle(
        field(*walls), unit(1, "soldiers", ground(1, 5)), unit(2, "aliens", ground(11, 11))
    )
    events = fight.submit(ThrowGrenade(1, CENTER))
    damaged = [event.obstacle for event in events if isinstance(event, ObstacleDamaged)]
    assert damaged == [1, 3, 7, 9]


def test_a_blast_still_damages_what_is_behind_a_wall() -> None:
    # The same obstacles as ever take damage, even where people are safe.
    solid = wall(1, BETWEEN, HIGH, hp=99)
    behind = crate(2, 7, 5, LOW)
    assert obstacles_in_blast(BattleMap(field(solid, behind)), CENTER, FRAG) == [1, 2]


def test_a_blast_goes_over_the_ground_between_two_heights() -> None:
    # Up to 7 higher or lower, bare ground protects nobody within 2 tiles.
    for height in (-7, -4, 4, 7):
        land = with_tiles(
            field(), lambda tile, up=height: tile._replace(height=up if tile.x > 5 else 0)
        )
        reached = blast_tiles(BattleMap(land), CENTER, FRAG.blast)
        assert reached == blast_tiles(BattleMap(field()), CENTER, FRAG.blast)


@pytest.mark.parametrize(("hp", "throws"), [(1, True), (99, False)])
def test_a_bot_counts_on_walls_that_would_break(hp: int, *, throws: bool) -> None:
    # A soldier is next to the alien, with a wall between them.
    wall_between = wall(1, BETWEEN, HIGH, hp=hp)
    fight = battle(
        field(wall_between, height=6),
        unit(1, "soldiers", ground(5, 1)),
        replace(unit(3, "soldiers", BESIDE), grenades=()),
        unit(2, "aliens", CENTER, hp=1),
    )
    fight.units[3].actions = 0
    order, _ = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
    # If the wall breaks, the grenade would hurt their own side.
    assert (order == ThrowGrenade(1, CENTER)) != throws


@pytest.mark.parametrize("seed", range(6))
def test_what_bots_expect_is_what_happens(seed: int) -> None:
    dice = Dice(seed, "map")
    setup = new_battle(seed)
    for _ in range(15):
        battle_map = BattleMap(setup.map)
        floors = sorted(battle_map.floors)
        center = floors[dice.roll(0, len(floors) - 1)]
        expected = hurt_by(battle_map, center, FRAG, battle_map.floors)
        for obstacle in obstacles_in_blast(battle_map, center, FRAG):
            battle_map.damage(obstacle, FRAG.wall_damage)
        assert expected == blast_tiles(battle_map, center, FRAG.blast) & battle_map.floors


def test_asking_what_would_break_changes_nothing() -> None:
    battle_map = BattleMap(field(wall(1, BETWEEN, HIGH), door(2, Edge(5, 5, 0, NORTH_EDGE))))
    before = battle_map.sight.visible_from(CENTER, 9)
    without = battle_map.without([1, 2])
    assert (set(battle_map.obstacles), set(without.obstacles)) == ({1, 2}, set())
    assert BESIDE in without.sight.visible_from(CENTER, 9)
    assert without.paths.step_cost(CENTER, BESIDE) is not None
    assert battle_map.sight.visible_from(CENTER, 9) == before
    assert battle_map.paths.step_cost(CENTER, BESIDE) is None
    assert battle_map.obstacle_hp[1] == 6


def test_a_low_wall_on_top_of_a_step_is_a_high_one_from_below() -> None:
    # The ground is 4 higher from column 6 on. Without the wall, nothing protects anybody there.
    for obstacles, hurt in (([], True), ([wall(1, BETWEEN, LOW, hp=99)], False)):
        step = with_tiles(
            field(*obstacles), lambda tile: tile._replace(height=4 if tile.x > 5 else 0)
        )
        assert (ground(7, 5) in blast_tiles(BattleMap(step), CENTER, FRAG.blast)) == hurt


ROOF_EDGE, HILLSIDE = Position(5, 5, 1), ground(6, 5)


def roof_beside_a_hill() -> BattleMap:
    """Raise the ground from column 6 on to the height of a roof that ends in column 5."""
    roof = tuple(Position(x, y, 1) for x in range(3, 6) for y in range(3, 8))
    data = field(roof=roof)
    return BattleMap(
        with_tiles(data, lambda tile: tile._replace(height=8 if tile.level or tile.x > 5 else 0))
    )


@pytest.mark.parametrize(
    ("center", "other"), [(ROOF_EDGE, HILLSIDE), (HILLSIDE, ROOF_EDGE)], ids=["roof", "hill"]
)
def test_a_blast_reaches_a_roof_and_a_hill_of_the_same_height(
    center: Position, other: Position
) -> None:
    reached = blast_tiles(roof_beside_a_hill(), center, FRAG.blast)
    assert other in reached
    # Nobody under the roof is hurt.
    assert not any(tile.level == 0 and tile.x < 6 for tile in reached)


def test_height_and_not_the_level_says_who_is_in_reach() -> None:
    # The same surface is on level 0 in one half of the map and on level 1 in the other.
    battle_map = roof_beside_a_hill()
    flat = blast_tiles(BattleMap(field()), ground(5, 5), FRAG.blast)
    reached = blast_tiles(battle_map, ROOF_EDGE, FRAG.blast)
    assert {tile[:2] for tile in reached} == {tile[:2] for tile in flat}


def test_a_blast_goes_through_a_stairwell_and_not_through_the_floor_beside_it() -> None:
    battle_map = BattleMap(around(HOUSE))
    # From the upper end, the lower stair is 6 below and the tile in front of it 8 below.
    from_above = blast_tiles(battle_map, TOP, FRAG.blast)
    assert LOWER in from_above
    assert not {FOOT, at(3, 0), at(3, 1)} & from_above
    # The way back up is as open as the way down.
    assert TOP in blast_tiles(battle_map, LOWER, FRAG.blast)
    assert at(3, 1, 1) not in blast_tiles(battle_map, at(3, 1), FRAG.blast)
