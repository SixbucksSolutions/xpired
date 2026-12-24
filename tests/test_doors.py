"""Doors: what they block, how they open and close, and who learns about it."""

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

import slow_sight
from helpers import battle, crate, door, field, ground, pane, unit, wall, with_tiles
from twins import without_rust
from xpired import codec, terrain
from xpired.battle import Battle, IllegalOrderError, first_difference, replay
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, HUNTER, Bot, Temper, play, view_for
from xpired.drawing import NOTHING, ROOF, WAYS, Building, to_map, turn
from xpired.events import (
    UNKNOWN_UNIT,
    DoorBlocked,
    DoorUsed,
    EndTurn,
    Event,
    Move,
    ObstacleDamaged,
    Overwatch,
    Shoot,
    ShotFired,
    ThrowGrenade,
    UnitKilled,
    UnitMoved,
    UnitRevealed,
    UnitSpotted,
    UseDoor,
    Weapon,
)
from xpired.games import choices_for
from xpired.map_data import (
    ANYTHING,
    EXPLOSIONS,
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    distance_squared,
)
from xpired.places.farm import CHAPEL
from xpired.rules import RULES
from xpired.scenario import new_battle
from xpired.terrain import generate
from xpired.themes import FARM
from xpired.weapons import RIFLE, SNIPER_RIFLE

STEP_COST, VAULT_COST = RULES.step_cost, RULES.vault_cost

DOOR = 99
# The tiles on both sides of the door.
WEST, EAST = ground(4, 5), ground(5, 5)
FAR_WEST, FAR_EAST = ground(1, 5), ground(9, 5)


def divided(
    height: int = HIGH,
    toughness: int = ANYTHING,
    *,
    is_open: bool = False,
    swings_into: Position = EAST,
) -> MapData:
    """Return a field with a high wall from top to bottom and one door in it."""
    walls = [wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12) if y != 5]
    way_through = door(DOOR, Edge(5, 5, 0, WEST_EDGE), height, toughness, is_open=is_open)
    return field(*walls, replace(way_through, swings_into=swings_into))


def fight_at_the_door(
    *,
    soldier: Position = WEST,
    alien: Position = FAR_EAST,
    is_open: bool = False,
    swings_into: Position = EAST,
) -> Battle:
    return battle(
        divided(is_open=is_open, swings_into=swings_into),
        unit(1, "soldiers", soldier, hp=99),
        unit(2, "aliens", alien, hp=99),
    )


def door_events(events: list[Event]) -> list[DoorUsed]:
    return [event for event in events if isinstance(event, DoorUsed)]


def test_a_closed_door_hides_and_protects_and_an_open_one_does_not() -> None:
    battle_map = BattleMap(divided())
    for is_open in (False, True, False):
        assert battle_map.sight.can_see(FAR_WEST, FAR_EAST) == is_open
        assert (FAR_EAST in battle_map.sight.visible_from(FAR_WEST, 9)) == is_open
        cost = STEP_COST if is_open else VAULT_COST
        assert battle_map.paths.step_cost(WEST, EAST) == cost
        assert battle_map.paths.step_cost(EAST, WEST) == cost
        assert battle_map.paths.reach(FAR_WEST)[FAR_EAST][0] == 7 * STEP_COST + cost
        cover = (0, None) if is_open else (HIGH_COVER, DOOR)
        assert battle_map.cover(EAST, FAR_WEST) == cover
        assert battle_map.use_door(DOOR) != is_open


@pytest.mark.parametrize("is_open", [False, True])
def test_a_destroyed_door_is_gone_whether_it_was_open_or_not(*, is_open: bool) -> None:
    battle_map = BattleMap(divided(is_open=is_open))
    assert battle_map.sight.can_see(FAR_WEST, FAR_EAST) == is_open
    assert battle_map.damage(DOOR, 99) == 0
    assert battle_map.sight.can_see(FAR_WEST, FAR_EAST)
    assert FAR_EAST in battle_map.sight.visible_from(FAR_WEST, 9)
    assert battle_map.paths.step_cost(WEST, EAST) == STEP_COST
    assert battle_map.doors_beside(WEST) == ()
    assert not battle_map.open_doors


def test_a_half_glass_door_hides_nothing_and_gives_low_cover() -> None:
    battle_map = BattleMap(divided(LOW))
    assert battle_map.sight.can_see(FAR_WEST, FAR_EAST)
    assert battle_map.cover(EAST, FAR_WEST) == (LOW_COVER, DOOR)
    assert battle_map.paths.step_cost(WEST, EAST) == VAULT_COST


@given(
    st.lists(
        st.tuples(
            st.builds(
                Edge,
                st.integers(0, 7),
                st.integers(0, 7),
                st.just(0),
                st.sampled_from([WEST_EDGE, NORTH_EDGE]),
            ),
            st.sampled_from([None, False, True]),
            st.sampled_from([LOW, HIGH]),
        ),
        min_size=1,
        max_size=30,
        unique_by=lambda placed: placed[0],
    ),
    st.lists(st.tuples(st.integers(0, 29), st.booleans()), max_size=8),
)
def test_remembered_answers_are_right_after_doors_move(
    placed: list[tuple[Edge, bool | None, int]], changes: list[tuple[int, bool]]
) -> None:
    # A door in the south or east wall of the map has no tile to swing into.
    obstacles = [
        wall(i, edge, height)
        if is_open is None or 7 in edge[:2]
        else door(i, edge, height, is_open=is_open)
        for i, (edge, is_open, height) in enumerate(placed)
    ]
    data = field(*obstacles, width=7, height=7)
    worn = BattleMap(data)
    corners = [ground(x, y) for x in (0, 3, 6) for y in (0, 3, 6)]
    for target, breaks in changes:
        # Ask first, so that there are old answers to get wrong.
        for corner in corners:
            worn.sight.visible_from(corner, 7)
            worn.paths.reach(corner)
        if target in worn.obstacles and breaks:
            worn.damage(target, 99)
        elif target in worn.obstacles and worn.obstacles[target].starts_open is not None:
            worn.use_door(target)
    now = (
        o if o.starts_open is None else replace(o, starts_open=o.id in worn.open_doors)
        for o in worn.obstacles.values()
    )
    fresh = BattleMap(replace(data, obstacles=tuple(now)))
    for corner in corners:
        assert worn.sight.visible_from(corner, 7) == fresh.sight.visible_from(corner, 7)
        assert worn.paths.reach(corner) == fresh.paths.reach(corner)
        for tile in fresh.floors:
            assert worn.sight.sight_line(corner, tile) == fresh.sight.sight_line(corner, tile)


@pytest.mark.parametrize("first", [0, 50])
def test_sight_on_whole_maps_agrees_with_the_witness_when_doors_move(first: int) -> None:
    def doors_of(battle_map: BattleMap) -> list[ObstacleData]:
        return [o for o in battle_map.obstacles.values() if o.starts_open is not None]

    maps = (BattleMap(generate(seed).map) for seed in range(first, first + 50))
    battle_map = next(battle_map for battle_map in maps if len(doors_of(battle_map)) >= 4)
    doors = doors_of(battle_map)
    for _ in range(2):
        for each in doors:
            assert each.edge is not None
            tile = Position(*each.edge[:3])
            if tile not in battle_map.floors:
                continue
            near = {at for at in battle_map.tiles if distance_squared(tile, at) <= 36}
            sees = {at for at in near if slow_sight.sees(battle_map, tile, at)}
            assert battle_map.sight.visible_from(tile, 6) == sees
        for each in doors:
            battle_map.use_door(each.id)


@pytest.mark.parametrize("is_open", [False, True])
def test_a_shot_leaves_a_half_glass_door_and_breaks_the_glass_wall_behind_it(
    *, is_open: bool
) -> None:
    data = divided(LOW, is_open=is_open)
    behind = pane(100, Edge(7, 5, 0, WEST_EDGE))
    obstacles = tuple(
        replace(thing, glass=True) if thing.id == DOOR else thing for thing in data.obstacles
    )
    fight = battle(
        replace(data, obstacles=(*obstacles, behind)),
        unit(1, "soldiers", FAR_WEST, hp=99),
        unit(2, "aliens", FAR_EAST, hp=99),
    )
    events = fight.submit(Shoot(1, 2))
    broken = [event.obstacle for event in events if isinstance(event, ObstacleDamaged)]
    assert broken == [100]


def test_a_closed_door_at_a_step_in_the_ground_is_too_high_to_go_through() -> None:
    data = divided()
    east_side = with_tiles(data, lambda at: at._replace(height=LOW if at.x >= 5 else 0))
    battle_map = BattleMap(east_side)
    # Once somebody has opened it, only the step is left to climb.
    for cost in (None, VAULT_COST, None):
        assert battle_map.paths.step_cost(WEST, EAST) == cost
        assert battle_map.paths.step_cost(EAST, WEST) == cost
        battle_map.use_door(DOOR)


def test_walking_through_a_door_opens_it_before_the_step() -> None:
    fight = fight_at_the_door(soldier=ground(3, 5))
    events = fight.submit(Move(1, (WEST, EAST, ground(6, 5))))
    opened = events.index(DoorUsed(1, DOOR, is_open=True))
    assert events.index(UnitMoved(1, WEST)) < opened
    # The alien comes into view while the soldier is still in front of the door.
    assert opened < events.index(UnitSpotted("soldiers", 2)) < events.index(UnitMoved(1, EAST))
    assert fight.map.open_doors == {DOOR}
    # It stays open, so nobody has to open it again.
    assert not door_events(fight.submit(Move(1, (EAST, WEST))))


def test_overwatch_fires_when_the_door_opens() -> None:
    fight = fight_at_the_door(alien=ground(4, 5), soldier=FAR_EAST)
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    events = fight.submit(Move(2, (EAST, ground(6, 5))))
    shot = next(event for event in events if isinstance(event, ShotFired))
    assert events.index(DoorUsed(2, DOOR, is_open=True)) < events.index(shot)
    assert events.index(shot) < events.index(UnitMoved(2, EAST))
    assert shot.end == WEST
    assert shot.cover == 0
    assert fight.units[2].position == ground(6, 5)


def test_whoever_is_shot_while_opening_a_door_does_not_go_through() -> None:
    for seed in range(20):
        fight = battle(
            divided(),
            unit(1, "soldiers", FAR_EAST, aim=200),
            unit(2, "aliens", WEST, hp=1),
            unit(3, "aliens", ground(0, 0)),
            seed=seed,
        )
        fight.submit(Overwatch(1))
        fight.submit(EndTurn())
        events = fight.submit(Move(2, (EAST,)))
        if any(isinstance(event, UnitKilled) for event in events):
            break
    else:
        pytest.fail("No shot ever hit.")
    assert fight.units[2].position == WEST
    assert fight.map.open_doors == {DOOR}


def test_a_door_that_swings_toward_the_walker_opens_even_with_somebody_behind_it() -> None:
    fight = fight_at_the_door(alien=EAST, swings_into=WEST)
    events = fight.submit(Move(1, (EAST,)))
    assert door_events(events) == [DoorUsed(1, DOOR, is_open=True)]
    assert UnitSpotted("soldiers", 2) in events
    assert fight.units[1].position == WEST


@pytest.mark.parametrize("is_open", [False, True])
def test_a_unit_beside_a_door_can_open_and_close_it(*, is_open: bool) -> None:
    fight = fight_at_the_door(is_open=is_open)
    assert (2 in fight.spotted["soldiers"]) == is_open
    for left in (1, 0):
        is_open = not is_open
        events = fight.submit(UseDoor(1, DOOR))
        assert door_events(events) == [DoorUsed(1, DOOR, is_open)]
        assert (DOOR in fight.map.open_doors) == is_open
        assert (2 in fight.spotted["soldiers"]) == is_open
        assert fight.units[1].position == WEST
        assert fight.units[1].actions == left
    with pytest.raises(IllegalOrderError):
        fight.submit(UseDoor(1, DOOR))


def test_nobody_on_overwatch_fires_at_a_unit_that_opens_a_door_without_moving() -> None:
    fight = fight_at_the_door(alien=WEST, soldier=FAR_EAST)
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    events = fight.submit(UseDoor(2, DOOR))
    assert 2 in fight.spotted["soldiers"]
    assert not any(isinstance(event, ShotFired) for event in events)
    assert fight.units[1].overwatch


def test_aliens_can_use_doors_from_the_other_side() -> None:
    fight = fight_at_the_door(alien=EAST)
    fight.submit(EndTurn())
    assert door_events(fight.submit(UseDoor(2, DOOR))) == [DoorUsed(2, DOOR, is_open=True)]


def test_only_a_door_beside_the_unit_can_be_used() -> None:
    # The soldier in the corner stands beside a wall, and no obstacle has the last ID.
    corner = fight_at_the_door(soldier=ground(4, 4))
    beside = fight_at_the_door()
    for fight, target in ((corner, DOOR), (corner, 5), (beside, DOOR + 1)):
        before = list(fight.events)
        with pytest.raises(IllegalOrderError):
            fight.submit(UseDoor(1, target))
        assert fight.events == before


@pytest.mark.parametrize("is_open", [False, True])
def test_a_destroyed_door_cannot_be_closed(*, is_open: bool) -> None:
    fight = battle(
        divided(toughness=EXPLOSIONS, is_open=is_open),
        unit(1, "soldiers", ground(3, 5), hp=99),
        unit(2, "aliens", FAR_EAST),
        unit(3, "soldiers", WEST, hp=99),
    )
    events = fight.submit(ThrowGrenade(1, WEST))
    assert any(isinstance(e, ObstacleDamaged) and (e.obstacle, e.hp) == (DOOR, 0) for e in events)
    assert fight.map.doors_beside(WEST) == ()
    with pytest.raises(IllegalOrderError):
        fight.submit(UseDoor(3, DOOR))


def test_both_sides_learn_of_a_door_but_not_always_who_used_it() -> None:
    fight = fight_at_the_door(alien=EAST)
    fight.submit(EndTurn())
    fight.submit(UseDoor(2, DOOR))
    fight.submit(UseDoor(2, DOOR))
    # The soldier could not see the alien when the door opened, but could when it closed.
    assert [event.unit for event in door_events(fight.known["aliens"])] == [2, 2]
    assert door_events(fight.known["soldiers"]) == [
        DoorUsed(UNKNOWN_UNIT, DOOR, is_open=True),
        DoorUsed(2, DOOR, is_open=False),
    ]


def test_choices_offer_doors_and_no_cover_from_one_that_will_be_open() -> None:
    fight = fight_at_the_door()
    choices = choices_for(fight, fight.units[1])
    assert choices.doors == (DOOR,)
    cover = {step.to: step.cover for step in choices.steps}
    assert cover[EAST] == (0, 0, 0, 0)
    assert cover[ground(5, 4)] == (0, 0, 0, HIGH_COVER)
    fight.submit(Overwatch(1))
    assert choices_for(fight, fight.units[1]).doors == ()


@pytest.mark.parametrize("temper", [CAREFUL, HUNTER])
def test_a_bot_does_not_wait_forever_behind_a_door(temper: Temper) -> None:
    fight = battle(divided(), unit(1, "soldiers", WEST), unit(2, "aliens", ground(5, 11)))
    fight.last_known["soldiers"][2] = FAR_EAST
    order, _ = Bot(fight.setup, "soldiers", temper).next_order(view_for(fight, "soldiers"))
    assert isinstance(order, Move)
    assert order.path[0] == EAST


@pytest.mark.parametrize("swings_into", [WEST, EAST])
@pytest.mark.parametrize("is_open", [False, True])
def test_somebody_known_where_a_door_swings_makes_the_order_illegal(
    *, is_open: bool, swings_into: Position
) -> None:
    other_side = EAST if swings_into == WEST else WEST
    friend = battle(
        divided(is_open=is_open, swings_into=swings_into),
        unit(1, "soldiers", other_side),
        unit(2, "aliens", ground(11, 11)),
        unit(3, "soldiers", swings_into),
    )
    enemy = battle(
        divided(LOW, is_open=is_open, swings_into=swings_into),
        unit(1, "soldiers", other_side),
        unit(2, "aliens", swings_into),
    )
    for fight in (friend, enemy):
        before = list(fight.events)
        assert choices_for(fight, fight.units[1]).doors == ()
        with pytest.raises(IllegalOrderError, match="something is in its way"):
            fight.submit(UseDoor(1, DOOR))
        assert fight.events == before
        assert fight.units[1].actions == 2
    # The one on the tile is the user now, and does not count.
    assert choices_for(friend, friend.units[3]).doors == (DOOR,)
    used = door_events(friend.submit(UseDoor(3, DOOR)))
    assert used == [DoorUsed(3, DOOR, is_open=not is_open)]


@pytest.mark.parametrize("is_open", [False, True])
def test_an_obstacle_where_a_door_swings_holds_it_until_it_is_gone(*, is_open: bool) -> None:
    data = divided(LOW, is_open=is_open)
    data = replace(data, obstacles=(*data.obstacles, crate(100, *EAST[:2], LOW)))
    fight = battle(data, unit(1, "soldiers", WEST), unit(2, "aliens", FAR_EAST))
    assert choices_for(fight, fight.units[1]).doors == ()
    with pytest.raises(IllegalOrderError):
        fight.submit(UseDoor(1, DOOR))
    with pytest.raises(IllegalOrderError):
        fight.submit(Move(1, (EAST,)))
    without_rust(fight)
    fight.map.damage(100, 99)
    assert choices_for(fight, fight.units[1]).doors == (DOOR,)
    assert door_events(fight.submit(UseDoor(1, DOOR)))


@pytest.mark.parametrize("order", [UseDoor(1, DOOR), Move(1, (WEST, EAST)), Move(1, (EAST,))])
def test_an_unseen_unit_holds_a_door_and_both_sides_learn_where_the_other_is(
    order: UseDoor | Move,
) -> None:
    walks_first = isinstance(order, Move) and len(order.path) > 1
    start = ground(3, 5) if walks_first else WEST
    fight = fight_at_the_door(soldier=start, alien=EAST)
    fight.submit(EndTurn())
    fight.submit(Overwatch(2))
    fight.submit(EndTurn())
    known = {side: len(events) for side, events in fight.known.items()}
    events = fight.submit(order)
    assert events[2 if walks_first else 1 :][-3:] == [
        DoorBlocked(1, DOOR),
        UnitRevealed("aliens", 1, WEST),
        UnitRevealed("soldiers", 2, EAST),
    ]
    assert fight.units[1].position == WEST
    assert fight.units[1].actions == 1
    assert fight.units[2].overwatch
    assert not fight.map.open_doors
    assert fight.last_known["aliens"] == {1: WEST}
    assert fight.last_known["soldiers"] == {2: EAST}
    assert fight.known["soldiers"][known["soldiers"] :][-2:] == [
        DoorBlocked(1, DOOR),
        UnitRevealed("soldiers", UNKNOWN_UNIT, EAST),
    ]
    assert fight.known["aliens"][known["aliens"] :] == [
        DoorBlocked(UNKNOWN_UNIT, DOOR),
        UnitRevealed("aliens", UNKNOWN_UNIT, WEST),
    ]
    assert first_difference(fight.events, replay(fight.events).events) is None


def test_choices_do_not_tell_that_somebody_unseen_holds_a_door() -> None:
    held = fight_at_the_door(alien=EAST)
    free = fight_at_the_door(alien=ground(11, 11))
    assert choices_for(held, held.units[1]) == choices_for(free, free.units[1])
    # They stay the same after the side has found out the hard way.
    held.submit(UseDoor(1, DOOR))
    assert choices_for(held, held.units[1]).doors == (DOOR,)


@pytest.mark.parametrize("temper", [CAREFUL, HUNTER])
def test_a_bot_tries_a_door_that_somebody_holds_once_a_turn(temper: Temper) -> None:
    fight = fight_at_the_door(alien=EAST)
    fight.last_known["soldiers"][2] = EAST
    bot = Bot(fight.setup, "soldiers", temper)
    for _ in range(2):
        for expected in (Move(1, (EAST,)), Overwatch(1), EndTurn()):
            order, _ = bot.next_order(view_for(fight, "soldiers"))
            assert order == expected
            fight.submit(order)
        fight.submit(EndTurn())
    assert sum(isinstance(event, DoorBlocked) for event in fight.events) == 2
    # From further away, it walks up to the door and stops there.
    fight = fight_at_the_door(soldier=ground(2, 5), alien=EAST)
    fight.last_known["soldiers"][2] = EAST
    order, _ = Bot(fight.setup, "soldiers", temper).next_order(view_for(fight, "soldiers"))
    assert order == Move(1, (ground(3, 5), WEST))


@pytest.mark.parametrize("temper", [CAREFUL, HUNTER])
def test_a_bot_does_not_wait_for_somebody_who_left_the_door(temper: Temper) -> None:
    fight = fight_at_the_door(alien=ground(11, 0))
    fight.last_known["soldiers"][2] = EAST
    order, _ = Bot(fight.setup, "soldiers", temper).next_order(view_for(fight, "soldiers"))
    fight.submit(order)
    assert fight.map.open_doors == {DOOR}


@pytest.mark.parametrize("swings_into", [WEST, EAST])
@pytest.mark.parametrize("weapon", [RIFLE, SNIPER_RIFLE], ids=lambda weapon: weapon.name)
def test_two_bots_at_a_held_door_get_out_of_it(swings_into: Position, weapon: Weapon) -> None:
    setup = battle(
        divided(swings_into=swings_into),
        unit(1, "soldiers", WEST, weapon=weapon),
        unit(2, "aliens", EAST, weapon=weapon),
    ).setup
    fight = play(setup)
    assert fight.ended
    assert fight.ended.winner
    assert fight.turn < 10
    assert sum(isinstance(event, DoorBlocked) for event in fight.events) <= 1


def test_a_drawing_says_what_kind_of_door_it_has() -> None:
    blank = " " * 9
    doors = to_map("Doors", ["....", "...."], [blank, "  ( ) }  ", blank, "  <      ", blank])
    assert [o.glass for o in doors.obstacles] == [False, False, False, True]
    found = [(o.kind, o.height, o.toughness, o.starts_open) for o in doors.obstacles]
    assert found == [
        ("wooden door", HIGH, ANYTHING, False),
        ("wooden door", HIGH, ANYTHING, True),
        ("steel door", HIGH, EXPLOSIONS, False),
        ("half-glass door", LOW, ANYTHING, False),
    ]
    assert all(o.crossable for o in doors.obstacles)


def test_a_door_swings_into_the_building_or_the_smaller_room() -> None:
    marks = [
        "             ",
        "             ",
        "  +-+-+-+-+  ",
        "  (   (   |  ",
        "  +-+-+ + +  ",
        "      |   )  ",
        "      +-+-+  ",
        "             ",
        "             ",
    ]
    roof = [NOTHING * 6, f"{NOTHING}{ROOF * 4}{NOTHING}", f"{NOTHING * 3}{ROOF * 2}{NOTHING}"]
    roof.append(NOTHING * 6)
    for way in range(WAYS):
        turned = turn(roof, way)
        data = to_map("House", turn(["." * 6] * 4, way), turn(marks, way), [Building("", turned)])
        inside = {(at.x, at.y) for at in data.structures[0].tiles}
        rooms = [o.swings_into for o in data.obstacles if o.starts_open is not None]
        assert len(rooms) == 3
        assert all(at and (at.x, at.y) in inside for at in rooms)
        # The room on the left has two tiles and the other one four.
        letters = turn(["......", ".LLRR.", "...RR.", "......"], way)
        found = sorted(letters[at.y][at.x] for at in rooms if at)
        assert found == ["L", "L", "R"], way


def test_a_path_leads_to_a_door(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(terrain, "THEMES", (FARM._replace(main=(CHAPEL,), more_places=(0, 0)),))
    for seed in range(8):
        data = generate(seed).map
        (way_in,) = (o.edge for o in data.obstacles if o.starts_open is not None)
        assert way_in is not None
        x, y, _, axis = way_in
        sides = {(x, y), (x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE))}
        inside = {(at.x, at.y) for at in data.structures[0].tiles}
        ((outside_x, outside_y),) = sides - inside
        outside = BattleMap(data).tiles[ground(outside_x, outside_y)]
        assert outside.terrain in {FARM.path, FARM.road}, seed


def test_a_saved_battle_with_doors_replays_exactly(tmp_path: Path) -> None:
    fights = [play(new_battle(seed)).events for seed in range(30)]
    used = [events for events in fights if door_events(events)]
    assert len(used) >= 3
    for events in used:
        codec.save(tmp_path / "battle.jsonl", events)
        loaded = codec.load(tmp_path / "battle.jsonl")
        assert first_difference(events, replay(loaded).events) is None


def test_a_door_opens_when_whoever_stood_in_its_way_is_dead() -> None:
    fight = battle(
        divided(LOW, UNBREAKABLE),
        unit(1, "soldiers", FAR_WEST),
        unit(2, "soldiers", WEST, hp=99),
        unit(3, "aliens", EAST, hp=3),
        unit(4, "aliens", ground(11, 11)),
    )
    assert choices_for(fight, fight.units[2]).doors == ()
    assert UnitKilled(3, 1) in fight.submit(ThrowGrenade(1, EAST))
    assert choices_for(fight, fight.units[2]).doors == (DOOR,)
    assert door_events(fight.submit(UseDoor(2, DOOR))) == [DoorUsed(2, DOOR, is_open=True)]


def test_doors_are_listed_by_their_ids_whatever_their_place_in_the_map() -> None:
    doors = [
        door(9, Edge(1, 1, 0, WEST_EDGE)),
        door(4, Edge(1, 2, 0, NORTH_EDGE), is_open=True),
        door(7, Edge(1, 1, 0, WEST_EDGE)),
        door(5, Edge(2, 1, 0, WEST_EDGE)),
    ]
    data = field(*doors)
    fight = battle(data, unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(9, 9)))
    assert choices_for(fight, fight.units[1]).doors == (4, 5, 7, 9)
    events = fight.submit(Move(1, (ground(0, 1),)))
    assert [event.door for event in events if isinstance(event, DoorUsed)] == [7, 9]
