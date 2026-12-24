"""What `Games` does for a person who plays in the browser. The rules are tested in Rust."""

from collections.abc import Callable
from dataclasses import fields, replace
from functools import partial
from itertools import count
from pathlib import Path
from time import process_time

import pytest

from fight_orders import path_to
from helpers import battle, field, ground, unit
from landscapes import with_floors, with_hills
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import CAREFUL, Bot, play, view_for
from xpired.dice import Dice
from xpired.events import (
    UNKNOWN_UNIT,
    BattleEnded,
    BattleStarted,
    BuildingCollapsed,
    EndTurn,
    EnemySighted,
    Event,
    Move,
    Order,
    OrderGiven,
    Overwatch,
    Reload,
    Shoot,
    SightChanged,
    TeamBriefed,
    ThrowGrenade,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
)
from xpired.games import (
    Blast,
    Game,
    GameError,
    Games,
    GameSummary,
    PlayerUpdate,
    UnitChoices,
    blast_of,
    choices_for,
)
from xpired.map_data import MapData, Position
from xpired.rules import RULES
from xpired.scenario import new_battle

LOAD_LIMIT_SECONDS = 0.5


def pick(dice: Dice, update: PlayerUpdate) -> Order:
    """Choose one of the orders that are offered. Most of them are moves, so a kind comes first."""
    kinds: dict[str, list[Order]] = {}

    def offer(*orders: Order) -> None:
        for order in orders:
            kinds.setdefault(order.tag, []).append(order)

    for each in update.choices:
        offer(*(Shoot(each.unit, shot.target) for shot in each.shots))
        offer(*(ThrowGrenade(each.unit, tile) for tile in each.throws[::9]))
        offer(*(Move(each.unit, path_to(each, step.to)) for step in each.steps[::9]))
        offer(*[Overwatch(each.unit)] * each.overwatch, *[Reload(each.unit)] * each.reload)
    if not kinds:
        return EndTurn()
    orders = kinds[sorted(kinds)[dice.roll(0, len(kinds) - 1)]]
    return orders[dice.roll(0, len(orders) - 1)]


class Listener:
    """What somebody knows who hears everything the soldiers are sent, and nothing else.

    It gets only events, and fails when one names an enemy whom the soldiers do not see. What it has
    worked out from them can then be compared with the battle, which knows everything.
    """

    def __init__(self) -> None:
        self.own: set[int] = set()
        # Where everybody is that the soldiers see, themselves included, and their health.
        self.people: dict[int, tuple[Position, int]] = {}

    def hear(self, event: Event) -> None:
        named = {getattr(event, role, UNKNOWN_UNIT) for role in ("unit", "target", "by")}
        if not isinstance(event, EnemySighted):
            assert named <= self.own | set(self.people) | {UNKNOWN_UNIT}, event
        match event:
            case TeamBriefed():
                assert event.side == "soldiers"
                self.people = {each.id: (each.position, each.hp) for each in event.units}
                self.own = set(self.people)
            case EnemySighted():
                self.people[event.unit.id] = (event.unit.position, event.hp)
            case UnitMoved():
                self.people[event.unit] = (event.to, self.people[event.unit][1])
            case UnitDamaged():
                self.people[event.unit] = (self.people[event.unit][0], event.hp)
            case UnitLost() | UnitKilled():
                del self.people[event.unit]
            case OrderGiven() | SightChanged():
                assert event.side == "soldiers"
            case _:
                assert event.tag not in {"battle_started", "unit_spotted"}


def test_a_player_is_sent_exactly_what_the_soldiers_see() -> None:
    enemies = 0
    for seed in range(5):
        fight = Battle(new_battle(seed))
        game, listener = Game(1, fight), Listener()
        bot = Bot(fight.setup, "soldiers", CAREFUL)
        update = game.update()
        while True:
            for event in update.events:
                listener.hear(event)
            in_view = [fight.units[enemy] for enemy in fight.spotted["soldiers"]]
            there = [*fight.living("soldiers"), *in_view]
            assert listener.people == {each.id: (each.position, each.hp) for each in there}
            enemies += len(in_view)
            if update.over:
                break
            order, _ = bot.next_order(view_for(fight, "soldiers"))
            update = game.give(order)
        assert game.update().choices == ()
    assert enemies


def test_a_loaded_game_continues_exactly(tmp_path: Path) -> None:
    first = Games(tmp_path)
    left, dice = first.start(6), Dice(6, "map")
    learned = list(left.events)
    for _ in range(25):
        left = first.give(1, pick(dice, left))
        learned += left.events
    # The first `Games` played this battle, and the second one has only the file. Whatever is not in
    # the file, such as where the dice are, would make them go different ways.
    save, copy = tmp_path / "1.jsonl", tmp_path / "copy" / "1.jsonl"
    copy.parent.mkdir()
    copy.write_bytes(save.read_bytes())
    second = Games(copy.parent)
    left, right = first.load(1), second.load(1)
    assert left == right
    assert list(left.events) == learned
    assert not left.over
    while not left.over:
        order = pick(dice, left)
        left, right = first.give(1, order), second.give(1, order)
        assert left == right
    assert save.read_bytes() == copy.read_bytes()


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


def test_the_list_of_saves_tells_only_what_the_player_knows(tmp_path: Path) -> None:
    Games(tmp_path).start(5)
    # Another process goes on with the same folder.
    games = Games(tmp_path)
    assert games.start(6).game == 2
    codec.save(tmp_path / "3.jsonl", play(new_battle(7)).events)
    listed = games.list()
    assert [(save.game, save.playable) for save in listed] == [(3, True), (2, True), (1, True)]
    saves = {save.game: save for save in listed}
    expected = {1: (5, 1, False), 2: (6, 1, False), 3: (7, play(new_battle(7)).turn, True)}
    assert {number: (save.map, save.turn, save.over) for number, save in saves.items()} == {
        number: (new_battle(seed).map.name, turn, over)
        for number, (seed, turn, over) in expected.items()
    }
    assert [saves[1].winner, saves[2].winner] == [None, None]
    assert saves[3].winner
    # Whoever adds a field has to decide whether a player may know it before the battle is over.
    told = {each.name for each in fields(GameSummary)}
    assert told == {"game", "map", "turn", "over", "winner", "playable", "saved_at"}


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


def with_three_floors() -> BattleStarted:
    """Return the first battle on a map with one of the tallest buildings there are."""
    setups = map(new_battle, count())
    return next(each for each in setups if any(tile.level == 3 for tile in each.map.tiles))


# Seed 32 has large buildings, so that more floors on them make a large map.
@pytest.mark.timing
@pytest.mark.parametrize(
    ("start", "change"),
    [
        (partial(new_battle, 32), unchanged),
        (partial(new_battle, 32), with_hills),
        (partial(new_battle, 32), with_floors),
        (partial(new_battle, 32), with_hills_and_floors),
        (partial(new_battle, 32), with_ruins),
        (with_three_floors, unchanged),
    ],
)
def test_loading_and_starting_stay_under_the_limit(
    tmp_path: Path, start: Callable[[], BattleStarted], change: Callable[[MapData], MapData]
) -> None:
    setup = start()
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


def test_nothing_offered_or_previewed_tells_where_somebody_unseen_stands() -> None:
    def offered(hidden: Position) -> tuple[UnitChoices, Blast]:
        fight = battle(
            field(), unit(1, "soldiers", ground(2, 5), sight=2), unit(2, "aliens", hidden)
        )
        assert not fight.spotted["soldiers"]
        return choices_for(fight, fight.units[1]), blast_of(fight, ThrowGrenade(1, ground(4, 5)))

    # The soldier at 2, 5 sees only 2 tiles far. The alien is at 6, 5, where the soldier could go
    # and the grenade would hurt somebody. Everything that is offered has to be the same as when the
    # alien is far away in a corner. A tile that is missing would tell the player where it is.
    in_the_way = ground(6, 5)
    choices, blast = offered(in_the_way)
    assert in_the_way in {step.to for step in choices.steps}
    assert in_the_way in blast.tiles
    assert (choices, blast) == offered(ground(11, 11))


def test_a_game_is_over_when_the_last_alien_dies_in_its_own_turn() -> None:
    fight = battle(
        field(),
        unit(1, "soldiers", ground(0, 5), aim=200, sight=8),
        unit(2, "aliens", ground(11, 5), hp=1, sight=2),
        # With these numbers, the shot on overwatch hits for sure. The alien sees nobody, so it
        # comes closer.
        rules=replace(RULES, highest_chance=100, reaction_percent=100),
    )
    game = Game(1, fight)
    game.give(Overwatch(1))
    # The game asks its bot for orders until the aliens' turn is over.
    assert game.give(EndTurn()).over
    assert fight.events[-2:] == [UnitKilled(2, 1), BattleEnded("soldiers", "eliminated", 1)]
