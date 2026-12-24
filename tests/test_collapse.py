"""Buildings that come down when more than half of their supports are gone.

Most tests use one long hut on open ground. A grenade through its western windows breaks 8 of its 13
supports, and it needs 7 of them.
"""

from collections.abc import Callable, Iterable
from dataclasses import replace

import pytest

import slow_sight
from helpers import battle, crate, ground, unit
from landscapes import with_floors, with_hills
from twins import without_rust
from xpired import codec
from xpired.battle import Battle, landing, replay
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, HUNTER, Bot, Temper, view_for
from xpired.drawing import DOORS, GRASS, NOTHING, ROOF, Building, to_map
from xpired.events import (
    SIDES,
    BuildingCollapsed,
    BuildingWeakened,
    DoorUsed,
    EndTurn,
    Event,
    Move,
    ObstacleDamaged,
    Overwatch,
    Shoot,
    ShotFired,
    Side,
    ThrowGrenade,
    UnitDamaged,
    UnitKilled,
    UnitMoved,
    UnitSetup,
    UseDoor,
)
from xpired.games import choices_for
from xpired.map_data import (
    EXPLOSIONS,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    MapData,
    Position,
    distance_squared,
)
from xpired.rules import RULES
from xpired.terrain import generate
from xpired.weapons import AUTOCANNON, FRAG

COLLAPSE_DAMAGE, FALL_DAMAGE = RULES.collapse_damage, RULES.fall_damage

WIDTH = 17
HEIGHT = 14
# What the grenade in most tests is aimed at. The tiles two steps away get hurt as well.
TARGET = ground(7, 4)


def village(*tops: int, door: str = " ") -> MapData:
    """Draw a hut for each row given: 5 tiles by 2, with its doorway in the southeast."""
    marks = [[" "] * (2 * WIDTH + 1) for _ in range(2 * HEIGHT + 1)]

    def put(x: int, y: int, down: int, across: int, mark: str) -> None:
        marks[2 * y + down][2 * x + across] = mark

    for top in tops:
        for x in range(6, 11):
            put(x, top, 0, 1, "-")
            put(x, top + 2, 0, 1, "-" if x < 10 else door)
        for y in (top, top + 1):
            put(6, y, 1, 0, "w")
            put(11, y, 1, 0, "|")
        put(9, top, 1, 1, "d")
        put(6, top - 1, 1, 1, "L")
    buildings = [
        Building(
            f"Hut {number}",
            [
                "".join(
                    ROOF if 6 <= x < 11 and y in (top, top + 1) else NOTHING for x in range(WIDTH)
                )
                for y in range(HEIGHT)
            ],
        )
        for number, top in enumerate(tops)
    ]
    return to_map("Village", [GRASS * WIDTH] * HEIGHT, ["".join(row) for row in marks], buildings)


def roof(x: int, y: int) -> Position:
    return Position(x, y, 1)


def soldier(at: Position, unit_id: int = 1, hp: int = 5) -> UnitSetup:
    return unit(unit_id, "soldiers", at, hp=hp)


def alien(
    at: Position, unit_id: int = 9, *, hp: int = 5, sight: int = 10, speed: int = 12
) -> UnitSetup:
    return unit(unit_id, "aliens", at, hp=hp, sight=sight, speed=speed)


THROWER = soldier(ground(2, 4))
BYSTANDER = alien(ground(16, 13))


def all_of[Kind: Event](events: Iterable[Event], kind: type[Kind]) -> list[Kind]:
    return [event for event in events if isinstance(event, kind)]


def broken(data: MapData, *others: UnitSetup, thrower: UnitSetup = THROWER) -> Battle:
    """Break the first hut. It comes down at the end of the aliens' turn, which is next."""
    fight = battle(data, thrower, *others)
    fight.submit(ThrowGrenade(1, TARGET))
    fight.submit(EndTurn())
    return fight


def test_walls_windows_and_pillars_carry_a_building() -> None:
    # From the northwest: a wall, a window, paper, bars, a trellis and mud. Inside are a pillar,
    # shelves and an altar.
    marks = [
        "         ",
        "         ",
        "   - w / ",
        "  ]I x  :",
        "   # - - ",
        "  |a    |",
        "   - - - ",
        "         ",
        "         ",
    ]
    hall = Building("Hall", ["    ", " ^^^", " ^^^", "    "])
    data = to_map("Hall", ["...."] * 4, marks, [hall])
    kinds = {each.id: each.kind for each in data.obstacles}
    (built,) = data.structures
    carrying = sorted(kinds[each] for each in built.supports)
    assert carrying == ["mud wall", "pillar", *["wall"] * 8, "window"]
    assert built.needs == 6
    assert {"parapet", "paper wall", "iron bars", "trellis", "shelves", "altar"} <= {
        kinds[each] for each in built.obstacles
    }


def test_no_door_carries_a_building() -> None:
    gap = village(4).structures[0]
    for letter in sorted(DOORS):
        data = village(4, door=letter)
        (door,) = [each.id for each in data.obstacles if each.starts_open is not None]
        (hut,) = data.structures
        assert door in hut.obstacles
        assert door not in hut.supports
        assert (len(hut.supports), hut.needs) == (len(gap.supports), gap.needs)


@pytest.mark.parametrize("letter", ["(", ")", "}"])
def test_doors_go_with_their_building_and_the_others_stay(letter: str) -> None:
    data = village(4, 9, door=letter)
    first, second = (each.id for each in data.obstacles if each.starts_open is not None)
    fight = broken(data, alien(ground(10, 11)), alien(ground(10, 6), 10, hp=9))
    assert fight.map.doors_beside(ground(10, 6)) == (first,)
    (event,) = all_of(fight.submit(EndTurn()), BuildingCollapsed)
    assert first not in {rubble.id for rubble in event.rubble}
    assert first not in fight.map.obstacles
    assert fight.map.doors_beside(ground(10, 6)) == ()
    assert fight.map.paths.step_cost(ground(10, 6), ground(10, 5)) == 2
    is_open = letter == ")"
    assert fight.map.open_doors == ({second} if is_open else set())
    assert fight.map.obstacles[second].swings_into == ground(10, 10)
    fight.submit(EndTurn())
    assert choices_for(fight, fight.units[10]).doors == ()
    assert choices_for(fight, fight.units[9]).doors == (second,)
    assert DoorUsed(9, second, is_open=not is_open) in fight.submit(UseDoor(9, second))


def test_a_ladder_that_is_gone_gives_no_sight() -> None:
    fight = broken(village(4), BYSTANDER)
    (link,) = fight.map.links
    assert link.b in fight.map.sight.visible_from(link.a, 9)
    fight.submit(EndTurn())
    assert link.b not in fight.map.sight.visible_from(link.a, 9)


def test_a_building_with_hardly_any_supports_never_collapses() -> None:
    def tent(south: str) -> tuple[int, int]:
        blank = " " * 7
        marks = [blank, blank, "   -   ", "  | |  ", f"   {south}   ", blank, blank]
        data = to_map("Tent", ["..."] * 3, marks, [Building("Tent", ["   ", " ^ ", "   "])])
        (built,) = data.structures
        return len(built.supports), built.needs

    assert tent("/") == (3, 0)
    assert tent("-") == (4, 2)


def test_every_building_that_can_collapse_needs_half_of_its_supports() -> None:
    for seed in range(100):
        data = generate(seed).map
        obstacles = {each.id: each for each in data.obstacles}
        for building in data.structures:
            assert set(building.supports) <= set(building.obstacles)
            assert all(obstacles[each].toughness == EXPLOSIONS for each in building.supports)
            count = len(building.supports)
            assert building.needs == ((count + 1) // 2 if count >= 4 else 0), seed


def test_a_building_stands_as_long_as_half_of_its_supports_do() -> None:
    battle_map = BattleMap(village(4))
    building = battle_map.structures[0]
    assert (len(building.supports), building.needs) == (13, 7)
    for support in building.supports[:6]:
        battle_map.damage(support, 99)
    assert not battle_map.weakened()
    battle_map.damage(building.supports[6], 99)
    assert battle_map.weakened() == [0]


@pytest.mark.parametrize("side", SIDES)
def test_the_other_side_gets_a_whole_turn_to_get_out(side: Side) -> None:
    first = replace(THROWER, side=side)
    second = replace(BYSTANDER, side="aliens" if side == "soldiers" else "soldiers")
    fight = battle(village(4), first, second)
    if side == "aliens":
        fight.submit(EndTurn())
    events = fight.submit(ThrowGrenade(1, TARGET))
    assert all_of(events, BuildingWeakened) == [BuildingWeakened(0, second.side)]
    assert not all_of(fight.submit(EndTurn()), BuildingCollapsed)
    fight.submit(Move(9, (ground(15, 13),)))
    assert fight.unsafe() == set(village(4).structures[0].tiles)
    events = fight.submit(EndTurn())
    assert [event.building for event in all_of(events, BuildingCollapsed)] == [0]
    assert not fight.unsafe()
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    assert len(all_of(fight.events, BuildingCollapsed)) == 1


def test_both_sides_are_told_wherever_they_are() -> None:
    fight = broken(village(4), BYSTANDER)
    fight.submit(EndTurn())
    assert not fight.spotted["aliens"]
    for side in SIDES:
        assert len(all_of(fight.known[side], BuildingWeakened)) == 1
        assert len(all_of(fight.known[side], BuildingCollapsed)) == 1


def test_more_damage_does_not_delay_a_collapse() -> None:
    fight = broken(village(4), alien(ground(13, 4), hp=99))
    events = fight.submit(ThrowGrenade(9, ground(10, 5)))
    assert all_of(events, ObstacleDamaged)
    assert not all_of(events, BuildingWeakened)
    assert all_of(fight.submit(EndTurn()), BuildingCollapsed)


def test_supports_become_rubble_and_everything_else_is_gone() -> None:
    data = village(4)
    fight = broken(data, BYSTANDER)
    building = fight.map.structures[0]
    left = [each for each in building.supports if each in fight.map.obstacles]
    assert len(left) == 5
    (event,) = all_of(fight.submit(EndTurn()), BuildingCollapsed)
    assert [rubble.id for rubble in event.rubble] == left
    before = {each.id: each for each in data.obstacles}
    for rubble in event.rubble:
        assert (rubble.height, rubble.crossable, rubble.cover) == (LOW, True, LOW_COVER)
        assert rubble.toughness == EXPLOSIONS
        assert not rubble.glass
        assert rubble.edge == before[rubble.id].edge
        assert fight.map.obstacle_hp[rubble.id] == rubble.hp
    # The table, the parapets, the roof and the ladder.
    assert list(fight.map.obstacles.values()) == list(event.rubble)
    assert not [tile for tile in fight.map.tiles if tile.level]
    assert not fight.map.links
    assert ground(9, 4) in fight.map.floors
    assert not fight.map.structures


def test_people_walk_see_and_hide_where_a_building_stood() -> None:
    fight = broken(village(4), BYSTANDER)
    north, inside = ground(10, 3), ground(10, 4)
    assert fight.map.paths.step_cost(north, inside) is None
    assert not fight.map.sight.can_see(ground(10, 1), ground(10, 5))
    fight.submit(EndTurn())
    # Over the rubble, and straight through a gap.
    assert fight.map.paths.step_cost(north, inside) == 3
    assert fight.map.paths.step_cost(ground(7, 3), ground(7, 4)) == 2
    assert fight.map.sight.can_see(ground(10, 1), ground(10, 5))
    assert fight.map.cover_around(inside) == (LOW_COVER, LOW_COVER, 0, 0)
    assert ground(10, 5) in fight.sight["soldiers"]
    assert not any(tile.level for side in SIDES for tile in fight.sight[side])


def test_only_explosions_break_rubble() -> None:
    fight = broken(village(4), alien(ground(10, 7), hp=99, sight=12))
    fight.submit(EndTurn())
    fight.submit(Move(1, tuple(ground(x, 4) for x in (3, 4, 5))))
    south = Edge(9, 6, 0, NORTH_EDGE)
    (rubble,) = fight.map.barriers[south].owners
    fight.submit(EndTurn())
    fight.submit(ThrowGrenade(9, ground(9, 6)))
    assert rubble not in fight.map.obstacles

    walls = broken(
        village(4), alien(ground(10, 4), hp=99), thrower=replace(THROWER, weapon=AUTOCANNON)
    )
    walls.submit(EndTurn())
    without_rust(walls)
    walls.units[1].position = ground(13, 4)
    events = walls.submit(Shoot(1, 9))
    assert not all_of(events, ObstacleDamaged)


def test_somebody_on_the_roof_falls() -> None:
    fight = broken(village(4), alien(roof(10, 5)))
    events = fight.submit(EndTurn())
    fallen = events.index(UnitMoved(9, ground(10, 5)))
    assert events[fallen + 1] == UnitDamaged(9, FALL_DAMAGE, 5 - FALL_DAMAGE)
    assert fight.units[9].position == ground(10, 5)


def test_whoever_falls_lands_on_the_nearest_free_tile() -> None:
    # Somebody stands right below one of them, and the other lands before anybody else can.
    aliens = (alien(roof(10, 5)), alien(ground(10, 5), 10, hp=9), alien(roof(10, 4), 11))
    fight = broken(village(4), *aliens)
    fight.submit(EndTurn())
    assert fight.units[9].position == ground(9, 5)
    assert fight.units[10].position == ground(10, 5)
    assert fight.units[11].position == ground(10, 4)


def test_landing_prefers_the_surface_right_below() -> None:
    battle_map = BattleMap(with_floors(village(4)))
    top = Position(8, 5, 3)
    below = Position(8, 5, 2)
    assert landing(battle_map, top, frozenset()) == below
    beside = landing(battle_map, top, frozenset({below}))
    assert beside.level == 2
    assert abs(beside.x - 8) + abs(beside.y - 5) == 1


def test_somebody_inside_is_hurt_and_somebody_beside_it_is_not() -> None:
    fight = broken(village(4), alien(ground(10, 5)), alien(ground(11, 5), 10))
    events = fight.submit(EndTurn())
    damage = UnitDamaged(9, COLLAPSE_DAMAGE, 5 - COLLAPSE_DAMAGE)
    assert all_of(events, UnitDamaged) == [damage]


def test_the_side_that_caused_it_is_hurt_as_well() -> None:
    fight = broken(village(4), soldier(ground(10, 5), 2), BYSTANDER)
    assert [event.unit for event in all_of(fight.submit(EndTurn()), UnitDamaged)] == [2]


def test_every_storey_counts() -> None:
    data = with_floors(village(4))
    # On top, on the floor below that, and on the ground.
    aliens = (
        alien(Position(10, 5, 3), hp=20),
        alien(Position(9, 5, 2), 10, hp=20),
        alien(ground(10, 4), 11, hp=20),
    )
    fight = broken(data, *aliens)
    fight.submit(EndTurn())
    assert [fight.units[each].hp for each in (9, 10, 11)] == [
        20 - 3 * FALL_DAMAGE,
        20 - 2 * FALL_DAMAGE - COLLAPSE_DAMAGE,
        20 - COLLAPSE_DAMAGE,
    ]
    assert not any(tile.level for tile in fight.map.tiles)


def test_the_battle_goes_on_after_a_death_and_ends_after_the_last() -> None:
    fight = broken(village(4), alien(ground(10, 5), hp=3), alien(ground(16, 13), 10))
    events = fight.submit(EndTurn())
    assert UnitKilled(9, 1) in events
    assert fight.ended is None
    assert fight.active == "soldiers"
    assert all(9 not in fight.spotted[side] for side in SIDES)
    assert all(9 not in fight.last_known[side] for side in SIDES)
    fight = broken(village(4), alien(ground(10, 5), hp=3))
    fight.submit(EndTurn())
    assert fight.ended is not None
    assert (fight.ended.winner, fight.ended.reason) == ("soldiers", "eliminated")


def test_nobody_wins_when_both_sides_lose_their_last_unit_in_it() -> None:
    thrower = soldier(ground(10, 4), hp=3)
    fight = broken(village(4), alien(roof(10, 5), hp=2), thrower=thrower)
    fight.submit(EndTurn())
    assert fight.ended is not None
    assert (fight.ended.winner, fight.ended.reason) == (None, "eliminated")


def test_two_buildings_come_down_in_the_same_turn() -> None:
    fight = battle(
        village(4, 9),
        THROWER,
        soldier(ground(2, 9), 2),
        alien(roof(10, 5), hp=9),
        alien(ground(10, 9), 10),
    )
    # The second hut is hit first, but they still come down in the order of the map's list.
    fight.submit(ThrowGrenade(2, ground(7, 9)))
    fight.submit(ThrowGrenade(1, TARGET))
    assert [event.building for event in all_of(fight.events, BuildingWeakened)] == [1, 0]
    fight.submit(EndTurn())
    events = fight.submit(EndTurn())
    assert [event.building for event in all_of(events, BuildingCollapsed)] == [0, 1]
    assert [event.unit for event in all_of(events, UnitDamaged)] == [9, 10]
    assert not any(tile.level for tile in fight.map.tiles)


def test_a_building_comes_down_before_time_runs_out() -> None:
    fight = battle(village(4), THROWER, alien(ground(10, 5), hp=3), max_turns=1)
    fight.submit(ThrowGrenade(1, TARGET))
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    assert fight.ended is not None
    assert fight.ended.winner == "soldiers"


def row_of_two() -> MapData:
    """Draw two rooms that share the wall between them, which belongs to the western one."""
    marks = [
        "             ",
        "             ",
        "   - - - -   ",
        "  |   |   |  ",
        "   -     -   ",
        "   L     L   ",
        "             ",
    ]
    west = Building("West", ["      ", " ^^   ", "      "])
    east = Building("East", ["      ", "   ^^ ", "      "])
    return to_map("Row", ["......"] * 3, marks, [west, east])


def test_a_shared_wall_counts_only_for_the_first_building() -> None:
    battle_map = BattleMap(row_of_two())
    west, east = battle_map.structures.values()
    (shared,) = battle_map.barriers[Edge(3, 1, 0, WEST_EDGE)].owners
    assert shared in west.supports
    assert shared not in east.supports
    assert (len(east.supports), east.needs) == (4, 2)
    battle_map.collapse(0)
    # The wall is rubble now, and the second building stands as firmly as before.
    assert battle_map.obstacles[shared].kind == "rubble"
    assert Position(3, 1, 1) in battle_map.floors
    assert len(battle_map.links) == 1
    for support in east.supports[:2]:
        assert not battle_map.weakened()
        battle_map.damage(support, 99)
    assert not battle_map.weakened()
    battle_map.damage(east.supports[2], 99)
    assert battle_map.weakened() == [1]


def test_a_shared_wall_stays_when_the_second_building_collapses() -> None:
    battle_map = BattleMap(row_of_two())
    (shared,) = battle_map.barriers[Edge(3, 1, 0, WEST_EDGE)].owners
    battle_map.collapse(1)
    assert battle_map.obstacles[shared].kind == "wall"
    assert Position(2, 1, 1) in battle_map.floors


def test_a_side_learns_only_what_it_sees_of_the_people_in_it() -> None:
    thrower = replace(THROWER, sight=5)
    fight = broken(village(4), alien(roof(10, 5)), thrower=thrower)
    fight.submit(EndTurn())
    assert all_of(fight.known["aliens"], UnitDamaged)
    assert not all_of(fight.known["soldiers"], UnitDamaged)
    assert not all_of(fight.known["soldiers"], UnitMoved)
    assert not fight.last_known["soldiers"]


def test_a_side_looks_on_the_ground_for_somebody_it_last_saw_on_the_roof() -> None:
    thrower = replace(THROWER, sight=5)
    fight = broken(village(4), alien(roof(6, 4), sight=5), thrower=thrower)
    # The soldier is somewhere else before the alien moves, and so sees only its first step.
    without_rust(fight)
    fight.units[1].position = ground(0, 10)
    fight.submit(Move(9, tuple(roof(x, 4) for x in range(7, 11))))
    assert fight.last_known["soldiers"] == {9: roof(7, 4)}
    fight.submit(EndTurn())
    assert fight.last_known["soldiers"] == {9: ground(7, 4)}
    order, why = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
    assert isinstance(order, Move), why


def test_a_loaded_battle_continues_exactly_before_and_after_a_collapse() -> None:
    fight = battle(village(4), THROWER, alien(roof(10, 5), hp=9), alien(ground(10, 4), 10))
    fight.submit(ThrowGrenade(1, TARGET))
    for order in (EndTurn(), Move(10, (ground(11, 4),)), EndTurn(), Shoot(1, 9)):
        loaded = replay(codec.from_lines(codec.to_lines(fight.events)))
        assert loaded.events == fight.events
        assert loaded.known == fight.known
        assert loaded.unsafe() == fight.unsafe()
        if isinstance(order, Move):
            continue
        assert loaded.submit(order) == fight.submit(order)
    assert all_of(fight.events, BuildingCollapsed)


def test_a_bot_gets_out_in_time() -> None:
    crowd = (alien(roof(7, 5)), alien(ground(8, 5), 10, hp=9))
    fight = broken(village(4), *crowd, thrower=soldier(ground(2, 4), hp=99))
    bot = Bot(fight.setup, "aliens", HUNTER)
    while fight.active == "aliens" and not all_of(fight.events, BuildingCollapsed):
        inside = {each.id for each in fight.living("aliens") if each.position in fight.unsafe()}
        order, why = bot.next_order(view_for(fight, "aliens"))
        if inside and isinstance(order, Move) and order.unit in inside:
            assert why == "Getting out before the building collapses"
        fight.submit(order, why)
    after = fight.events[fight.events.index(all_of(fight.events, BuildingCollapsed)[0]) :]
    assert not all_of(after, UnitDamaged)


def test_a_bot_does_not_leave_through_a_door_that_somebody_holds() -> None:
    data = village(4, door="(")
    outside = ground(10, 6)
    obstacles = tuple(
        each if each.starts_open is None else replace(each, swings_into=outside)
        for each in data.obstacles
    )
    fight = broken(replace(data, obstacles=obstacles), alien(ground(10, 5)))
    for known, through_the_door in (({}, True), ({1: outside}, False)):
        fight.last_known["aliens"] = known
        order, why = Bot(fight.setup, "aliens", HUNTER).next_order(view_for(fight, "aliens"))
        assert why == "Getting out before the building collapses"
        assert isinstance(order, Move)
        assert (order.path[0] == outside) == through_the_door


@pytest.mark.parametrize("at", [roof(10, 5), roof(6, 4)])
def test_a_bot_without_the_time_to_get_out_fights_on(at: Position) -> None:
    # The second one stands at the ladder, which takes more than one of its actions.
    fight = broken(village(4), alien(at, speed=2))
    order, _ = Bot(fight.setup, "aliens", HUNTER).next_order(view_for(fight, "aliens"))
    assert not isinstance(order, Move)


@pytest.mark.parametrize("temper", [CAREFUL, HUNTER])
def test_a_bot_stays_out_of_a_building_that_is_about_to_collapse(temper: Temper) -> None:
    fight = broken(village(4), alien(ground(10, 7), sight=4))
    fight.last_known["aliens"][1] = ground(8, 4)
    view = view_for(fight, "aliens")
    bot = Bot(fight.setup, "aliens", temper)
    order, _ = bot.next_order(view)
    tempted, _ = bot.next_order(replace(view, unsafe=frozenset()))
    assert isinstance(tempted, Move)
    assert tempted.path[-1] in view.unsafe
    assert not (isinstance(order, Move) and view.unsafe & set(order.path))


@pytest.mark.parametrize("change", [with_hills, with_floors])
@pytest.mark.parametrize("seed", [3, 8, 19])
def test_sight_and_paths_are_right_after_a_collapse(
    seed: int, change: Callable[[MapData], MapData]
) -> None:
    data = change(generate(seed).map)
    worn = BattleMap(data)
    # Ask first, so that there are old answers to get wrong.
    for tile in sorted(worn.floors)[::20]:
        worn.sight.visible_from(tile, 9)
        worn.paths.neighbors(tile)
    building = data.structures[0]
    for support in building.supports[::3]:
        worn.damage(support, 99)
    worn.collapse(0)
    around = {(at.x + dx, at.y + dy) for at in building.tiles for dx in (-2, 2) for dy in (-2, 2)}
    near = sorted(at for at in worn.tiles if at[:2] in around | {at[:2] for at in building.tiles})
    assert near
    for a in near[::5]:
        assert worn.sight.visible_from(a, 9) == {
            b for b in worn.tiles if distance_squared(a, b) <= 81 and worn.sight.can_see(a, b)
        }
        for b in near[::7]:
            assert worn.sight.can_see(a, b) == slow_sight.sees(worn, a, b), (a, b)


def test_nobody_is_shut_in_after_a_collapse() -> None:
    for seed in range(100):
        data = generate(seed).map
        battle_map = BattleMap(data)
        for number in range(len(data.structures)):
            battle_map.collapse(number)
            standable = {tile for tile in battle_map.floors if battle_map.standable(tile)}
            assert set(battle_map.paths.reach(min(standable))) == standable, seed


def test_a_battle_saved_in_the_middle_of_everything_continues_exactly() -> None:
    data = village(4, door="(")
    data = replace(data, obstacles=(*data.obstacles, crate(100, 14, 12, LOW, hp=20)))
    (door,) = [each.id for each in data.obstacles if each.starts_open is not None]
    fight = battle(
        data,
        replace(THROWER, grenades=(FRAG, FRAG)),
        soldier(ground(10, 6), 2),
        replace(soldier(ground(8, 12), 3), weapon=AUTOCANNON),
        alien(ground(15, 12), hp=99),
        alien(ground(9, 5), 10, hp=99),
    )
    for order in (ThrowGrenade(1, TARGET), UseDoor(2, door), Overwatch(2), Shoot(3, 9)):
        fight.submit(order)
    loaded = replay(codec.from_lines(codec.to_lines(fight.events)))
    for each in (fight, loaded):
        assert each.units[1].grenades == (FRAG,)
        assert each.units[2].overwatch
        assert each.units[3].ammo == AUTOCANNON.clip - 1
        assert each.map.open_doors == {door}
        assert each.map.obstacle_hp[100] == 20 - AUTOCANNON.cover_damage
        assert list(each.collapsing) == [0]
    later: list[Event] = []
    for order in (
        EndTurn(),
        Move(10, (ground(10, 5),)),
        EndTurn(),
        ThrowGrenade(1, ground(7, 5)),
        Shoot(3, 9),
        EndTurn(),
    ):
        events = fight.submit(order)
        assert loaded.submit(order) == events
        later += events
    assert loaded.known == fight.known
    assert [shot.reaction for shot in all_of(later, ShotFired)] == [True, False]
    assert all_of(later, BuildingCollapsed)
    assert ObstacleDamaged(100, 6, 8) in later


def test_rubble_is_listed_by_its_ids_whatever_the_order_of_the_supports() -> None:
    data = village(3)
    turned = replace(data.structures[0], supports=data.structures[0].supports[::-1])
    for structure in (data.structures[0], turned):
        rubble = BattleMap(replace(data, structures=(structure,)), RULES).collapse(0)
        ids = [part.id for part in rubble]
        assert len(ids) > 1
        assert ids == sorted(ids)
