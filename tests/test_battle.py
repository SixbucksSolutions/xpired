from dataclasses import replace

import pytest

from helpers import battle, crate, field, ground, pane, unit, wall
from xpired.battle import IllegalOrderError, replay, shot_odds
from xpired.battle_map import BattleMap
from xpired.bots import HUNTER, Bot, view_for
from xpired.drawing import to_map
from xpired.events import (
    EndTurn,
    Event,
    Grenade,
    GrenadeExploded,
    Move,
    ObstacleDamaged,
    Overwatch,
    Reload,
    Shoot,
    ShooterRevealed,
    ShotFired,
    ThrowGrenade,
    UnitDamaged,
    UnitMoved,
    UnitSetup,
    UnitSpotted,
    Weapon,
)
from xpired.explosions import blast_tiles
from xpired.map_data import (
    ANYTHING,
    EXPLOSIONS,
    HIGH,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    POOR_COVER,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
)
from xpired.weapons import AUTOCANNON, FRAG, RIFLE, SHARD_GUN, SHOTGUN, SNIPER_RIFLE


def soldier(x: int, y: int, unit_id: int = 1, weapon: Weapon = RIFLE, **changes: int) -> UnitSetup:
    return unit(unit_id, "soldiers", ground(x, y), weapon, **changes)


def alien(x: int, y: int, unit_id: int = 2, weapon: Weapon = RIFLE, **changes: int) -> UnitSetup:
    return unit(unit_id, "aliens", ground(x, y), weapon, **changes)


def shots(events: list[Event]) -> list[ShotFired]:
    return [event for event in events if isinstance(event, ShotFired)]


def test_cover_lowers_the_chance_to_hit() -> None:
    open_field = BattleMap(field())
    low = BattleMap(field(wall(1, Edge(9, 5, 0, WEST_EDGE), LOW)))
    high = BattleMap(field(wall(1, Edge(9, 5, 0, WEST_EDGE), HIGH)))
    odds = [
        shot_odds(m, soldier(2, 5), ground(2, 5), ground(9, 5)) for m in (open_field, low, high)
    ]
    assert [o.chance for o in odds] == [70, 50, 30]
    assert [o.flanked for o in odds] == [True, False, False]


def test_close_range_helps_and_chances_stay_within_limits() -> None:
    open_field = BattleMap(field())
    assert shot_odds(open_field, soldier(0, 0, aim=60), ground(5, 5), ground(6, 5)).chance == 84
    assert shot_odds(open_field, soldier(0, 0, aim=200), ground(5, 5), ground(6, 5)).chance == 95
    assert shot_odds(open_field, soldier(0, 0, aim=0), ground(0, 5), ground(9, 5)).chance == 5


def test_shooting_uses_ammunition_and_ends_the_units_turn() -> None:
    fight = battle(field(), soldier(2, 5), alien(8, 5, hp=99))
    fight.submit(Shoot(1, 2))
    assert fight.units[1].ammo == 3
    with pytest.raises(IllegalOrderError, match="no actions left"):
        fight.submit(Shoot(1, 2))


def test_reload_uses_one_action_and_fills_the_clip() -> None:
    fight = battle(field(), soldier(2, 5, weapon=replace(RIFLE, clip=1)), alien(8, 5, hp=99))
    with pytest.raises(IllegalOrderError, match="already loaded"):
        fight.submit(Reload(1))
    fight.submit(Shoot(1, 2))
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    with pytest.raises(IllegalOrderError, match="out of ammunition"):
        fight.submit(Shoot(1, 2))
    fight.submit(Reload(1))
    fight.submit(Shoot(1, 2))


def test_illegal_orders_change_nothing() -> None:
    fight = battle(field(crate(1, 3, 5, HIGH)), soldier(2, 5), alien(11, 11))
    before = list(fight.events)
    illegal = [
        Shoot(1, 2),
        Shoot(2, 1),
        Move(1, ()),
        Move(1, (ground(3, 5),)),
        Move(1, (ground(4, 5),)),
        Move(1, tuple(ground(2, y) for y in (4, 5, 4, 5, 4, 5, 4))),
        ThrowGrenade(1, ground(11, 11)),
        Overwatch(9),
    ]
    for order in illegal:
        with pytest.raises(IllegalOrderError):
            fight.submit(order)
    assert fight.events == before
    assert fight.units[1].actions == 2


def test_overwatch_fires_once_at_a_moving_enemy() -> None:
    fight = battle(field(), soldier(0, 5), alien(9, 5, hp=99))
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    events = fight.submit(Move(2, (ground(8, 5), ground(7, 5), ground(6, 5))))
    assert len(shots(events)) == 1
    assert shots(events)[0].reaction
    assert shots(events)[0].chance == 49
    assert fight.units[2].position == ground(6, 5)


def test_unused_overwatch_ends_when_the_units_next_turn_starts() -> None:
    fight = battle(field(), soldier(0, 5), alien(9, 5))
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    assert not fight.units[1].overwatch


def test_alien_that_sees_farther_can_shoot_from_the_dark() -> None:
    fight = battle(field(), soldier(0, 5, sight=5, hp=99), alien(9, 5))
    fight.submit(EndTurn())
    assert fight.spotted == {"soldiers": set(), "aliens": {1}}
    events = fight.submit(Shoot(2, 1))
    assert ShooterRevealed("soldiers", 2, ground(9, 5)) in events
    assert fight.last_known["soldiers"] == {2: ground(9, 5)}
    assert fight.spotted["soldiers"] == set()


def test_walking_into_view_spots_the_enemy() -> None:
    fight = battle(field(), soldier(0, 5, sight=5), alien(7, 5, sight=5))
    events = fight.submit(Move(1, (ground(1, 5), ground(2, 5))))
    second_step = events.index(UnitMoved(1, ground(2, 5)))
    assert events.index(UnitSpotted("soldiers", 2)) > second_step


def test_grenade_hurts_everyone_nearby_and_breaks_walls() -> None:
    data = field(wall(1, Edge(6, 5, 0, WEST_EDGE), LOW))
    fight = battle(data, soldier(1, 5), alien(6, 5), alien(7, 5, 3), alien(11, 5, 4))
    events = fight.submit(ThrowGrenade(1, ground(6, 5)))
    assert [e.unit for e in events if isinstance(e, UnitDamaged)] == [2, 3]
    assert ObstacleDamaged(1, 8, 0) in events
    assert fight.map.edge_height(Edge(6, 5, 0, WEST_EDGE)) == 0


def test_grenade_can_land_in_water() -> None:
    pond = to_map("Pond", ["......", "..~~..", "......"], [" " * 13] * 7)
    fight = battle(pond, soldier(0, 1), alien(4, 1))
    blast = blast_tiles(fight.map, ground(3, 1), FRAG.blast)
    assert {ground(2, 1), ground(3, 1)} <= blast
    events = fight.submit(ThrowGrenade(1, ground(3, 1)))
    assert [e.unit for e in events if isinstance(e, UnitDamaged)] == [2]


def test_shot_stopped_by_cover_damages_the_cover() -> None:
    data = field(wall(1, Edge(9, 5, 0, WEST_EDGE), HIGH))
    for seed in range(200):
        fight = battle(data, soldier(3, 5), alien(9, 5), seed=seed)
        events = fight.submit(Shoot(1, 2))
        if shots(events)[0].result == "cover":
            assert 30 < shots(events)[0].roll <= 70
            assert any(isinstance(e, ObstacleDamaged) for e in events)
            assert fight.units[2].hp == 5
            return
    pytest.fail("No seed produced a shot stopped by cover.")


@pytest.mark.parametrize("toughness", [ANYTHING, EXPLOSIONS, UNBREAKABLE])
def test_shots_are_stopped_by_cover_they_cannot_damage(toughness: int) -> None:
    hp = 0 if toughness == UNBREAKABLE else 2
    data = field(wall(1, Edge(9, 5, 0, WEST_EDGE), HIGH, hp, toughness))
    results: set[str] = set()
    # An autocannon damages the cover with every shot.
    for seed in range(30):
        fight = battle(data, soldier(3, 5, weapon=AUTOCANNON), alien(9, 5, hp=99), seed=seed)
        events = fight.submit(Shoot(1, 2))
        results.add(shots(events)[0].result)
        damaged = [e for e in events if isinstance(e, ObstacleDamaged)]
        assert damaged == ([ObstacleDamaged(1, 6, 0)] if toughness == ANYTHING else [])
        assert (1 in fight.map.obstacles) == (toughness != ANYTHING)
    assert "cover" in results


@pytest.mark.parametrize("toughness", [ANYTHING, EXPLOSIONS, UNBREAKABLE])
def test_grenades_break_everything_but_the_unbreakable(toughness: int) -> None:
    hp = 0 if toughness == UNBREAKABLE else 8
    data = field(replace(crate(1, 6, 5, LOW, hp), toughness=toughness))
    fight = battle(data, soldier(1, 5), alien(11, 11))
    events = fight.submit(ThrowGrenade(1, ground(5, 5)))
    damaged = [e for e in events if isinstance(e, ObstacleDamaged)]
    assert damaged == ([] if toughness == UNBREAKABLE else [ObstacleDamaged(1, 8, 0)])
    assert (1 in fight.map.obstacles) == (toughness == UNBREAKABLE)


def test_shot_records_the_line_it_took_around_a_corner() -> None:
    fight = battle(field(crate(1, 3, 5, HIGH)), soldier(2, 5), alien(8, 5, hp=99))
    shot = shots(fight.submit(Shoot(1, 2)))[0]
    assert shot.start in (ground(2, 4), ground(2, 6))
    assert shot.end == ground(8, 5)


def test_battle_ends_when_one_side_is_gone() -> None:
    fight = battle(field(), soldier(5, 5, aim=200), alien(6, 5, hp=1))
    for _ in range(5):
        if fight.ended:
            break
        fight.submit(Shoot(1, 2))
        if not fight.ended:
            fight.submit(EndTurn())
            fight.submit(EndTurn())
    assert fight.ended
    assert fight.ended.winner == "soldiers"
    with pytest.raises(IllegalOrderError, match="over"):
        fight.submit(EndTurn())


def test_battle_ends_without_a_winner_at_the_turn_limit() -> None:
    fight = battle(field(), soldier(0, 0), alien(11, 11), max_turns=2)
    for _ in range(4):
        fight.submit(EndTurn())
    assert fight.ended
    assert fight.ended.winner is None
    assert fight.ended.reason == "turn_limit"


def carrying(setup: UnitSetup, *grenades: Grenade) -> UnitSetup:
    return replace(setup, grenades=grenades)


def test_a_grenade_has_its_own_range_blast_and_damage() -> None:
    big = replace(FRAG, reach=9, blast=9, damage=2, wall_blast=4, wall_damage=5)
    data = field(wall(1, Edge(12, 5, 0, WEST_EDGE), LOW), width=16)
    thrower = carrying(soldier(1, 5, sight=14), big)
    fight = battle(data, thrower, alien(10, 5), alien(13, 5, 3), alien(14, 5, 4))
    with pytest.raises(IllegalOrderError, match="too far"):
        fight.submit(ThrowGrenade(1, ground(11, 5)))
    events = fight.submit(ThrowGrenade(1, ground(10, 5)))
    assert GrenadeExploded(1, ground(10, 5), 9) in events
    hurt = [(e.unit, e.amount) for e in events if isinstance(e, UnitDamaged)]
    assert hurt == [(2, 2), (3, 2)]
    assert ObstacleDamaged(1, 5, 1) in events


def test_the_first_grenade_is_thrown_first() -> None:
    small = replace(FRAG, blast=1, damage=1)
    fight = battle(field(), carrying(soldier(1, 5), small, FRAG), alien(6, 5, hp=99))
    for grenade in (small, FRAG):
        events = fight.submit(ThrowGrenade(1, ground(6, 5)))
        assert GrenadeExploded(1, ground(6, 5), grenade.blast) in events
        assert [e.amount for e in events if isinstance(e, UnitDamaged)] == [grenade.damage]
        fight.submit(EndTurn())
        fight.submit(EndTurn())
    with pytest.raises(IllegalOrderError, match="no grenades"):
        fight.submit(ThrowGrenade(1, ground(6, 5)))


def test_a_bot_reads_the_grenade_it_would_throw() -> None:
    enemies = (alien(9, 5), alien(12, 5, 3))
    wide = replace(FRAG, reach=9, blast=9)
    for grenade, throws in ((FRAG, False), (wide, True)):
        fight = battle(field(width=16), carrying(soldier(1, 5, sight=14), grenade), *enemies)
        order, _ = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
        assert isinstance(order, ThrowGrenade) == throws


def damaged(events: list[Event]) -> list[ObstacleDamaged]:
    return [event for event in events if isinstance(event, ObstacleDamaged)]


def glass_row(x: int, first_id: int = 1) -> list[ObstacleData]:
    """Put a glass wall across the whole map, on the west edge of a column."""
    return [pane(first_id + y, Edge(x, y, 0, WEST_EDGE)) for y in range(12)]


def test_nobody_has_cover_behind_glass() -> None:
    edge = Edge(9, 5, 0, WEST_EDGE)
    glass = BattleMap(field(pane(1, edge)))
    odds = shot_odds(glass, soldier(2, 5), ground(2, 5), ground(9, 5))
    assert odds == shot_odds(BattleMap(field()), soldier(2, 5), ground(2, 5), ground(9, 5))
    assert odds.flanked
    assert glass.cover_around(ground(9, 5)) == (0, 0, 0, 0)
    # Something else on the same edge still protects, and glass takes nothing away from it.
    for other in (crate(2, 8, 5, LOW), wall(2, edge, LOW)):
        both = BattleMap(field(pane(1, edge), other))
        behind = shot_odds(both, soldier(2, 5), ground(2, 5), ground(9, 5))
        assert (behind.cover, behind.cover_owner, behind.flanked) == (LOW_COVER, 2, False)


@pytest.mark.parametrize(
    "weapon", [RIFLE, SHOTGUN, SNIPER_RIFLE, AUTOCANNON, SHARD_GUN], ids=lambda weapon: weapon.name
)
def test_every_shot_shatters_the_glass_on_its_way(weapon: Weapon) -> None:
    # The target is behind a low wall, so that some shots hit that. The tough glass breaks too.
    data = field(
        pane(1, Edge(8, 5, 0, WEST_EDGE)),
        pane(2, Edge(5, 5, 0, WEST_EDGE), hp=50),
        pane(3, Edge(10, 5, 0, WEST_EDGE)),
        wall(4, Edge(9, 5, 0, WEST_EDGE), LOW, toughness=EXPLOSIONS),
    )
    results: set[str] = set()
    for seed in range(60):
        fight = battle(data, soldier(4, 5, weapon=weapon), alien(9, 5, hp=99), seed=seed)
        events = fight.submit(Shoot(1, 2))
        results.add(shots(events)[0].result)
        assert damaged(events) == [ObstacleDamaged(2, 50, 0), ObstacleDamaged(1, 50, 0)]
        assert set(fight.map.obstacles) == {3, 4}
    assert {"hit", "cover", "miss"} <= results


def test_glass_changes_nothing_about_the_shot_itself() -> None:
    for seed in range(30):
        clear, glazed = (
            battle(field(*glass), soldier(4, 5), alien(9, 5), seed=seed).submit(Shoot(1, 2))
            for glass in ([], glass_row(7))
        )
        assert shots(clear) == shots(glazed)
        assert [e for e in glazed if not isinstance(e, ObstacleDamaged)] == clear
        # The glass breaks after the shot and before anybody is hurt.
        assert [type(event) for event in glazed[1:3]] == [ShotFired, ObstacleDamaged]


def test_a_wire_fence_does_not_shatter() -> None:
    fence = replace(pane(1, Edge(7, 5, 0, WEST_EDGE)), cover=POOR_COVER, glass=False)
    fight = battle(field(fence), soldier(2, 5), alien(9, 5, hp=99))
    assert damaged(fight.submit(Shoot(1, 2))) == []


def test_a_shot_through_a_window_leaves_the_wall_below_it() -> None:
    window = replace(wall(1, Edge(7, 5, 0, WEST_EDGE), LOW), glass=True)
    fight = battle(field(window), soldier(2, 5), alien(9, 5, hp=99))
    assert damaged(fight.submit(Shoot(1, 2))) == []


def test_a_shot_shatters_glass_on_the_line_it_took_around_a_corner() -> None:
    glass = [pane(10 + y, Edge(6, y, 0, WEST_EDGE)) for y in (4, 5, 6)]
    fight = battle(field(crate(1, 3, 5, HIGH), *glass), soldier(2, 5), alien(8, 5, hp=99))
    events = fight.submit(Shoot(1, 2))
    shot = shots(events)[0]
    assert shot.start == ground(2, 6)
    broken = tuple(event.obstacle for event in damaged(events))
    # The line starts in row 6 and is in row 5 by the time it gets to the glass.
    assert broken == (15,)
    assert BattleMap(fight.setup.map).sight.shattered_by(shot.start, shot.end) == broken


def test_a_reaction_shot_shatters_glass() -> None:
    fight = battle(field(*glass_row(4)), soldier(0, 5), alien(9, 5, hp=99))
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    events = fight.submit(Move(2, (ground(8, 5),)))
    assert shots(events)[0].reaction
    assert damaged(events) == [ObstacleDamaged(6, 1, 0)]


def test_a_grenade_breaks_glass() -> None:
    fight = battle(field(*glass_row(7)), soldier(2, 5), alien(11, 11))
    events = fight.submit(ThrowGrenade(1, ground(6, 5)))
    assert [(event.obstacle, event.hp) for event in damaged(events)] == [(5, 0), (6, 0), (7, 0)]


def test_a_squad_shoots_out_a_shop_front_and_walks_in() -> None:
    # Behind the glass, a high wall ends right at the gap.
    data = field(*glass_row(4), wall(20, Edge(4, 5, 0, NORTH_EDGE), HIGH))
    fight = battle(data, soldier(3, 5), soldier(3, 6, 3), alien(8, 5, hp=99))
    way_in = Move(3, (ground(3, 5), ground(4, 5)))
    assert ground(4, 5) not in fight.map.paths.reach(ground(3, 5))
    with pytest.raises(IllegalOrderError, match="no way"):
        fight.submit(Move(1, (ground(4, 5),)))
    fight.submit(Shoot(1, 2))
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    fight.submit(Move(1, (ground(4, 5),)))
    assert fight.units[1].position == ground(4, 5)
    fight.submit(Move(1, (ground(5, 5),)))
    fight.submit(way_in)
    assert fight.units[3].position == ground(4, 5)
    assert replay(fight.events).events == fight.events


def test_sight_and_paths_know_at_once_that_glass_is_gone() -> None:
    # A unit at 4, 5 can lean north past the end of the high wall once no glass is in the way.
    data = field(
        wall(1, Edge(5, 5, 0, WEST_EDGE), HIGH),
        pane(2, Edge(4, 5, 0, NORTH_EDGE)),
        pane(3, Edge(4, 6, 0, NORTH_EDGE)),
    )
    battle_map = BattleMap(data)
    here = ground(4, 5)
    assert battle_map.sight.sight_points(here) == (here,)
    assert ground(9, 5) not in battle_map.sight.visible_from(here, 9)
    assert battle_map.paths.step_cost(here, ground(4, 4)) is None
    battle_map.damage(2, 1)
    assert battle_map.sight.sight_points(here) == (here, ground(4, 4))
    assert ground(9, 5) in battle_map.sight.visible_from(here, 9)
    assert battle_map.paths.step_cost(here, ground(4, 4)) == 2


def test_a_bot_walks_through_glass_that_somebody_broke() -> None:
    fight = battle(field(*glass_row(6)), soldier(4, 5), alien(11, 5, sight=1))
    fight.sight["soldiers"] = frozenset()
    fight.spotted["soldiers"].clear()

    def next_path() -> tuple[Position, ...]:
        order, _ = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
        return order.path if isinstance(order, Move) else ()

    assert all(tile.x < 6 for tile in next_path())
    fight.map.damage(6, 1)
    assert next_path()[-1].x >= 6
