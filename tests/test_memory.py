"""What a side remembers about an enemy it can no longer see."""

from dataclasses import replace

import pytest

from helpers import battle, door, field, ground, unit, wall
from test_collapse import TARGET, village
from twins import without_rust
from xpired.battle import Battle
from xpired.bots import HUNTER, Bot, view_for
from xpired.events import (
    EndTurn,
    Event,
    Move,
    Shoot,
    ThrowGrenade,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UseDoor,
)
from xpired.map_data import HIGH, WEST_EDGE, Edge, Position
from xpired.rules import RULES

# A high wall runs south from the northern end of the map and stops after row 5.
WALL = [wall(y + 1, Edge(6, y, 0, WEST_EDGE), HIGH) for y in range(6)]
SOLDIER = unit(1, "soldiers", ground(2, 3), hp=9, sight=6)


def behind_the_corner() -> Battle:
    """Let an alien walk north behind the wall. The soldier loses sight of it at (6, 4)."""
    fight = battle(field(*WALL), SOLDIER, unit(2, "aliens", ground(6, 7)))
    fight.submit(EndTurn())
    assert fight.spotted["soldiers"] == {2}
    fight.submit(Move(2, tuple(ground(6, y) for y in (6, 5, 4))))
    assert not fight.spotted["soldiers"]
    return fight


def moves_and_losses(events: list[Event]) -> list[Event]:
    return [event for event in events if isinstance(event, UnitMoved | UnitLost)]


def test_a_side_remembers_the_tile_behind_the_corner() -> None:
    fight = behind_the_corner()
    assert fight.last_known["soldiers"] == {2: ground(6, 4)}
    # A person is sent the same tile, and nothing about what the alien does from there on.
    seen = [
        *(UnitMoved(2, ground(6, y)) for y in (6, 5, 4)),
        UnitLost("soldiers", 2),
    ]
    assert moves_and_losses(fight.known["soldiers"]) == seen
    fight.submit(Move(2, (ground(6, 3), ground(6, 2))))
    assert fight.last_known["soldiers"] == {2: ground(6, 4)}
    assert moves_and_losses(fight.known["soldiers"]) == seen


def test_a_bot_searches_behind_the_corner() -> None:
    fight = behind_the_corner()
    fight.submit(EndTurn())
    order, why = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
    assert why == "Heading for an enemy's last known position"
    assert isinstance(order, Move)
    assert order.path[-1].y > SOLDIER.position.y


def test_a_side_forgets_the_tile_once_it_sees_that_nobody_is_there() -> None:
    fight = behind_the_corner()
    fight.submit(Move(2, tuple(ground(x, 3) for x in (7, 8, 9, 10))))
    fight.submit(EndTurn())
    without_rust(fight)
    fight.units[2].position = ground(11, 0)
    fight.submit(Move(1, tuple(ground(x, x + 1) for x in (3, 4))))
    assert ground(6, 4) not in fight.sight["soldiers"]
    assert fight.last_known["soldiers"] == {2: ground(6, 4)}
    fight.submit(Move(1, (ground(5, 6), ground(6, 6))))
    assert ground(6, 4) in fight.sight["soldiers"]
    assert not fight.last_known["soldiers"]


def test_an_enemy_behind_a_door_that_closes_is_where_it_was() -> None:
    row = [wall(y + 1, Edge(6, y, 0, WEST_EDGE), HIGH) for y in range(12) if y != 5]
    data = field(*row, door(20, Edge(6, 5, 0, WEST_EDGE), is_open=True))
    fight = battle(data, unit(1, "soldiers", ground(5, 5)), unit(2, "aliens", ground(9, 5)))
    assert fight.spotted["soldiers"] == {2}
    fight.submit(UseDoor(1, 20))
    assert fight.last_known["soldiers"] == {2: ground(9, 5)}


def test_an_enemy_is_where_it_was_when_its_last_witness_walks_away() -> None:
    fight = battle(field(*WALL), unit(1, "soldiers", ground(5, 6)), unit(2, "aliens", ground(7, 4)))
    assert fight.spotted["soldiers"] == {2}
    fight.submit(Move(1, (ground(4, 5), ground(4, 4))))
    assert fight.last_known["soldiers"] == {2: ground(7, 4)}


def test_an_enemy_is_where_it_was_when_its_last_witness_dies() -> None:
    fight = battle(
        field(*WALL),
        unit(1, "soldiers", ground(7, 6), hp=1),
        unit(2, "aliens", ground(7, 4), aim=200),
        unit(3, "soldiers", ground(2, 3)),
        rules=replace(RULES, highest_chance=100),
    )
    fight.submit(EndTurn())
    events = fight.submit(Shoot(2, 1))
    assert UnitKilled(1, 2) in events
    assert fight.last_known["soldiers"] == {2: ground(7, 4)}


@pytest.mark.parametrize("crowded", [False, True])
def test_nobody_can_tell_where_an_enemy_landed_out_of_sight(*, crowded: bool) -> None:
    """With somebody else right below, it lands beside that tile, which nobody saw."""
    below = [unit(8, "aliens", ground(6, 5), hp=9)] if crowded else []
    fight = battle(
        village(4),
        unit(1, "soldiers", ground(2, 4), hp=99, sight=5),
        unit(9, "aliens", Position(6, 5, 1), hp=9),
        *below,
    )
    fight.submit(ThrowGrenade(1, TARGET))
    fight.submit(EndTurn())
    assert 9 in fight.spotted["soldiers"]
    # The roof comes down at the moment when the soldier is too far away to see the ground there.
    without_rust(fight)
    fight.units[1].position = ground(0, 13)
    fight.submit(EndTurn())
    assert 9 not in fight.spotted["soldiers"]
    assert (fight.units[9].position == ground(6, 5)) is not crowded
    assert fight.last_known["soldiers"][9] == ground(6, 5)
