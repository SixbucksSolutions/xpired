from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from time import process_time

import pytest

from helpers import battle, crate, field, ground, pane, unit
from landscapes import with_floors, with_hills
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import CAREFUL, HUNTER, Bot, play, view_for
from xpired.dice import Dice
from xpired.events import (
    SIDES,
    UNKNOWN_UNIT,
    BattleStarted,
    BuildingCollapsed,
    DoorBlocked,
    DoorUsed,
    EndTurn,
    EnemySighted,
    Event,
    Move,
    Order,
    OrderGiven,
    Overwatch,
    Reload,
    Shoot,
    ShotFired,
    SightChanged,
    ThrowGrenade,
    UnitDamaged,
    UnitLost,
    UnitMoved,
    UseDoor,
)
from xpired.games import GameError, Games, PlayerUpdate, UnitChoices, choices_for
from xpired.map_data import HIGH, WEST_EDGE, Edge, MapData, Position
from xpired.scenario import new_battle
from xpired.weapons import FRAG

LOAD_LIMIT_SECONDS = 0.5
# Loading a battle also works out what every soldier can do next.
CHOICES_LIMIT_SECONDS = 0.15


def path_to(choices: UnitChoices, tile: Position) -> tuple[Position, ...]:
    before = {step.to: step.before for step in choices.steps}
    path: list[Position] = []
    while tile in before:
        path.append(tile)
        tile = before[tile]
    return tuple(reversed(path))


def every_order(choices: UnitChoices) -> list[Order]:
    orders: list[Order] = [Shoot(choices.unit, shot.target) for shot in choices.shots]
    orders += [ThrowGrenade(choices.unit, choice.at) for choice in choices.throws[::9]]
    orders += [Move(choices.unit, path_to(choices, step.to)) for step in choices.steps[::9]]
    orders += [Overwatch(choices.unit)] * choices.overwatch
    orders += [Reload(choices.unit)] * choices.reload
    orders += [UseDoor(choices.unit, door) for door in choices.doors]
    return orders


def pick(dice: Dice, update: PlayerUpdate) -> Order:
    orders = [order for choices in update.choices for order in every_order(choices)]
    return orders[dice.roll(0, len(orders) - 1)] if orders else EndTurn()


def play_randomly(games: Games, seed: int, limit: int = 1_000) -> tuple[int, list[Event]]:
    dice = Dice(seed)
    update = games.start(seed)
    learned = list(update.events)
    while not update.over and limit:
        update = games.give(update.game, pick(dice, update))
        learned += update.events
        limit -= 1
    return update.game, learned


@pytest.mark.parametrize("seed", range(5))
def test_every_choice_offered_is_allowed(tmp_path: Path, seed: int) -> None:
    games = Games(tmp_path)
    game, learned = play_randomly(games, seed)
    assert games.load(game).over
    assert list(games.load(game).events) == learned


@pytest.mark.parametrize("seed", range(5))
def test_player_learns_nothing_the_soldiers_cannot_see(tmp_path: Path, seed: int) -> None:
    _, learned = play_randomly(Games(tmp_path), seed)
    setup = learned[0]
    assert isinstance(setup, BattleStarted)
    known = {soldier.id for soldier in setup.units}
    assert known == {1, 2, 3, 4}
    soldiers, visible = set(known), set[int]()
    for event in learned[1:]:
        match event:
            case SightChanged():
                assert event.side == "soldiers"
                visible = (visible | set(event.gained)) - set(event.lost)
            case OrderGiven():
                assert event.side == "soldiers"
            case EnemySighted():
                known.add(event.unit.id)
            case UnitLost():
                known.remove(event.unit)
            case UnitMoved() if event.unit not in soldiers:
                x, y, level = event.to
                assert event.unit in known
                assert x + setup.map.width * (y + setup.map.height * level) in visible
            case UnitDamaged():
                assert event.unit in known
            case ShotFired() | DoorUsed() | DoorBlocked():
                assert event.unit in known | {UNKNOWN_UNIT}
            case _:
                pass


def test_unseen_shooter_is_not_named() -> None:
    fight = battle(
        field(width=24),
        unit(1, "soldiers", ground(2, 5), sight=5),
        unit(2, "aliens", ground(11, 5)),
    )
    fight.submit(EndTurn())
    fight.submit(Shoot(2, 1))
    shot = next(event for event in fight.known["soldiers"] if isinstance(event, ShotFired))
    assert shot.unit == UNKNOWN_UNIT
    assert next(e for e in fight.known["aliens"] if isinstance(e, ShotFired)).unit == 2


def test_enemy_behind_a_wall_is_not_in_the_setup() -> None:
    walls = [crate(y + 1, 5, y, HIGH) for y in range(12)]
    fight = battle(
        field(*walls), unit(1, "soldiers", ground(2, 5)), unit(2, "aliens", ground(8, 5))
    )
    assert not any(isinstance(event, EnemySighted) for event in fight.known["soldiers"])


@pytest.mark.parametrize("orders", [1, 7, 25])
def test_loaded_game_continues_exactly(tmp_path: Path, orders: int) -> None:
    first = Games(tmp_path)
    game, _ = play_randomly(first, seed=orders, limit=orders)
    save = tmp_path / f"{game}.jsonl"
    copy = tmp_path / "copy" / save.name
    copy.parent.mkdir()
    copy.write_bytes(save.read_bytes())
    second = Games(copy.parent)
    left, right = first.load(game), second.load(game)
    assert left == right
    dice = Dice(99)
    while not left.over:
        order = pick(dice, left)
        left, right = first.give(game, order), second.give(game, order)
        assert left == right
    assert save.read_bytes() == copy.read_bytes()


def test_bots_remember_nothing_between_orders() -> None:
    fight = Battle(new_battle(4))
    tempers = {"soldiers": CAREFUL, "aliens": HUNTER}
    experienced = {side: Bot(fight.setup, side, tempers[side]) for side in SIDES}
    while not fight.ended:
        side = fight.active
        view = view_for(fight, side)
        order, why = experienced[side].next_order(view)
        assert Bot(fight.setup, side, tempers[side]).next_order(view) == (order, why)
        fight.submit(order, why)


def test_refused_order_changes_nothing(tmp_path: Path) -> None:
    games = Games(tmp_path)
    update = games.start(1)
    save = (tmp_path / "1.jsonl").read_bytes()
    with pytest.raises(IllegalOrderError):
        games.give(update.game, Reload(1))
    assert games.load(update.game) == update
    assert (tmp_path / "1.jsonl").read_bytes() == save


def test_save_from_different_rules_is_refused(tmp_path: Path) -> None:
    fight = play(new_battle(1))
    changed = [
        replace(event, amount=event.amount + 1) if isinstance(event, UnitDamaged) else event
        for event in fight.events
    ]
    codec.save(tmp_path / "1.jsonl", changed)
    with pytest.raises(GameError, match="different rules"):
        Games(tmp_path).load(1)


def test_saves_are_listed_with_new_numbers(tmp_path: Path) -> None:
    Games(tmp_path).start(5)
    games = Games(tmp_path)
    assert games.start(6).game == 2
    assert {(save.game, save.seed, save.over) for save in games.list()} == {
        (1, 5, False),
        (2, 6, False),
    }


def fastest(action: Callable[[], object]) -> float:
    """Return the processor time of the best of three tries.

    That way, other programs that keep the computer busy do not decide the result.
    """

    def once() -> float:
        start = process_time()
        action()
        return process_time() - start

    return min(once() for _ in range(3))


def unchanged(data: MapData) -> MapData:
    return data


def with_hills_and_floors(data: MapData) -> MapData:
    return with_hills(with_floors(data))


def with_ruins(data: MapData) -> MapData:
    """Make every building collapse as soon as anything breaks one of its supports."""
    tall = with_hills_and_floors(data)
    fragile = (replace(each, needs=len(each.supports)) for each in tall.structures)
    return replace(tall, structures=tuple(fragile))


@pytest.mark.timing
@pytest.mark.parametrize(
    "change", [unchanged, with_hills, with_floors, with_hills_and_floors, with_ruins]
)
def test_loading_and_starting_stay_under_the_limit(
    tmp_path: Path, change: Callable[[MapData], MapData]
) -> None:
    setup = new_battle(1)
    setup = replace(setup, map=change(setup.map))
    # Nobody can die, so this battle uses every turn the rules allow.
    tough = replace(setup, units=tuple(replace(soldier, hp=500) for soldier in setup.units))
    longest = play(tough)
    assert longest.turn == setup.max_turns
    collapsed = any(isinstance(event, BuildingCollapsed) for event in longest.events)
    assert collapsed == (change == with_ruins)
    codec.save(tmp_path / "1.jsonl", longest.events)
    assert fastest(lambda: Games(tmp_path).load(1)) < LOAD_LIMIT_SECONDS
    assert fastest(lambda: Games(tmp_path).start(1)) < LOAD_LIMIT_SECONDS


@pytest.mark.timing
def test_choices_in_a_street_full_of_glass_stay_quick() -> None:
    glass = [pane(24 * x + y, Edge(x, y, 0, WEST_EDGE)) for x in range(3, 24, 3) for y in range(24)]
    squad = [unit(1 + i, "soldiers", ground(8 + i, 12)) for i in range(4)]
    fight = battle(field(*glass, width=24, height=24), *squad, unit(9, "aliens", ground(16, 12)))
    assert sum(bool(throw.glass) for throw in choices_for(fight, fight.units[1]).throws) > 100
    everybody = fight.living("soldiers")
    assert fastest(lambda: [choices_for(fight, one) for one in everybody]) < CHOICES_LIMIT_SECONDS


def test_choices_follow_the_grenade_that_would_be_thrown() -> None:
    short = replace(FRAG, reach=2)
    setup = replace(unit(1, "soldiers", ground(1, 5)), grenades=(short, FRAG))
    fight = battle(field(), setup, unit(2, "aliens", ground(11, 5)))
    choices = choices_for(fight, fight.units[1])
    assert choices.grenades == (short, FRAG)
    assert max(choice.at.x for choice in choices.throws) == 3
