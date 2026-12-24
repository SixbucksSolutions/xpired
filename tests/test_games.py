from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from itertools import count, pairwise, product
from pathlib import Path
from time import process_time

import pytest

from helpers import battle, crate, field, ground, unit, wall
from houses import FAR_WEST
from landscapes import with_floors, with_hills
from scenes import WEST, divided
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, HUNTER, Bot, play, view_for
from xpired.dice import Dice
from xpired.events import (
    SIDES,
    UNKNOWN_UNIT,
    BattleEnded,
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
    Side,
    SightChanged,
    TeamBriefed,
    ThrowGrenade,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UseDoor,
)
from xpired.games import Game, GameError, Games, PlayerUpdate, Step, UnitChoices, choices_for
from xpired.map_data import HIGH, WEST_EDGE, Edge, MapData, Position
from xpired.scenario import new_battle
from xpired.weapons import FRAG

LOAD_LIMIT_SECONDS = 0.5


def path_to(choices: UnitChoices, tile: Position) -> tuple[Position, ...]:
    before = {step.to: step.before for step in choices.steps}
    path: list[Position] = []
    while tile in before:
        path.append(tile)
        tile = before[tile]
    return tuple(reversed(path))


def every_order(choices: UnitChoices) -> list[Order]:
    orders: list[Order] = [Shoot(choices.unit, shot.target) for shot in choices.shots]
    orders += [ThrowGrenade(choices.unit, tile) for tile in choices.throws[::9]]
    orders += [Move(choices.unit, path_to(choices, step.to)) for step in choices.steps[::9]]
    orders += [Overwatch(choices.unit)] * choices.overwatch
    orders += [Reload(choices.unit)] * choices.reload
    orders += [UseDoor(choices.unit, door) for door in choices.doors]
    return orders


def pick(dice: Dice, update: PlayerUpdate) -> Order:
    """Pick a kind of order first, because most of them are moves."""
    orders = [order for choices in update.choices for order in every_order(choices)]
    if not orders:
        return EndTurn()
    kinds = sorted({order.tag for order in orders})
    kind = kinds[dice.roll(0, len(kinds) - 1)]
    orders = [order for order in orders if order.tag == kind]
    return orders[dice.roll(0, len(orders) - 1)]


def play_randomly(games: Games, seed: int, limit: int = 1_000) -> tuple[int, list[Event]]:
    return play_on(games, games.start(seed), Dice(seed, "map"), limit)


def play_on(
    games: Games, update: PlayerUpdate, dice: Dice, limit: int = 1_000
) -> tuple[int, list[Event]]:
    learned = list(update.events)
    while not update.over and limit:
        update = games.give(update.game, pick(dice, update))
        learned += update.events
        limit -= 1
    return update.game, learned


def test_every_choice_offered_is_allowed(tmp_path: Path) -> None:
    # People hardly ever stop beside a door by chance, so two of them start there.
    room = battle(
        divided(),
        unit(1, "soldiers", WEST, hp=30),
        unit(2, "soldiers", FAR_WEST, hp=30),
        unit(3, "aliens", ground(11, 11), hp=30),
    )
    codec.save(tmp_path / "1.jsonl", room.events)
    games = Games(tmp_path)
    played = [play_on(games, games.load(1), Dice(5, "map"))]
    played += [play_randomly(games, seed) for seed in range(5)]
    given: set[type[Order]] = set()
    for game, learned in played:
        assert games.load(game).over
        assert list(games.load(game).events) == learned
        given |= {type(event.order) for event in learned if isinstance(event, OrderGiven)}
    assert given == {Move, Shoot, ThrowGrenade, Overwatch, Reload, UseDoor, EndTurn}


@pytest.mark.parametrize("seed", range(5))
def test_player_learns_nothing_the_soldiers_cannot_see(tmp_path: Path, seed: int) -> None:
    _, learned = play_randomly(Games(tmp_path), seed)
    setup = learned[0]
    assert isinstance(setup, TeamBriefed)
    known = {soldier.id for soldier in setup.units}
    assert known == {1, 2, 3, 4}
    soldiers, visible = set(known), set[int]()
    for event, following in pairwise([*learned[1:], None]):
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
                in_view = x + setup.map.width * (y + setup.map.height * level) in visible
                # They also watch the step that takes somebody out of view, and none after it.
                assert in_view or following == UnitLost("soldiers", event.unit)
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


@pytest.mark.parametrize(("seed", "orders"), [(1, 1), (7, 7), (6, 25)])
def test_loaded_game_continues_exactly(tmp_path: Path, seed: int, orders: int) -> None:
    first = Games(tmp_path)
    game, _ = play_randomly(first, seed, limit=orders)
    save = tmp_path / f"{game}.jsonl"
    copy = tmp_path / "copy" / save.name
    copy.parent.mkdir()
    copy.write_bytes(save.read_bytes())
    second = Games(copy.parent)
    left, right = first.load(game), second.load(game)
    assert left == right
    assert not left.over
    dice = Dice(99, "map")
    while not left.over:
        order = pick(dice, left)
        left, right = first.give(game, order), second.give(game, order)
        assert left == right
    assert save.read_bytes() == copy.read_bytes()


def test_bots_remember_nothing_between_orders() -> None:
    # They open a door here, climb a building, throw, reload and shoot.
    fight = Battle(new_battle(37))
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
    assert new_battle(5).map.name != new_battle(6).map.name
    Games(tmp_path).start(5)
    games = Games(tmp_path)
    assert games.start(6).game == 2
    assert {(save.game, save.map, save.over) for save in games.list()} == {
        (1, new_battle(5).map.name, False),
        (2, new_battle(6).map.name, False),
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


def test_choices_follow_the_grenade_that_would_be_thrown() -> None:
    short = replace(FRAG, reach=2)
    setup = replace(unit(1, "soldiers", ground(1, 5)), grenades=(short, FRAG))
    fight = battle(field(), setup, unit(2, "aliens", ground(11, 5)))
    choices = choices_for(fight, fight.units[1])
    assert choices.grenades == (short, FRAG)
    assert ground(3, 5) in choices.throws
    assert ground(4, 5) not in choices.throws


def test_choices_do_not_tell_where_somebody_unseen_stands() -> None:
    def choices(hidden: Position) -> UnitChoices:
        fight = battle(
            field(), unit(1, "soldiers", ground(2, 5), sight=2), unit(2, "aliens", hidden)
        )
        assert not fight.spotted["soldiers"]
        return choices_for(fight, fight.units[1])

    in_the_way = ground(6, 5)
    offered = choices(in_the_way)
    assert {step.to: step.cost for step in offered.steps}[in_the_way] == 8
    assert offered == choices(ground(11, 11))


def test_a_shot_has_the_chance_that_was_shown() -> None:
    shots = 0
    for seed in range(4):
        fight = Battle(new_battle(seed))
        bots = {"soldiers": Bot(fight.setup, "soldiers", CAREFUL)}
        bots["aliens"] = Bot(fight.setup, "aliens", HUNTER)
        while not fight.ended:
            order, why = bots[fight.active].next_order(view_for(fight, fight.active))
            if not isinstance(order, Shoot):
                fight.submit(order, why)
                continue
            offered = choices_for(fight, fight.units[order.unit]).shots
            (shown,) = [shot for shot in offered if shot.target == order.target]
            events = fight.submit(order, why)
            shot = next(event for event in events if isinstance(event, ShotFired))
            assert (shot.chance, shot.cover, shot.flanked) == (
                shown.chance,
                shown.cover,
                shown.flanked,
            )
            shots += 1
    assert shots > 20


def last_part(battle_map: BattleMap, step: Step) -> str:
    """Say how a path gets to its last tile."""
    if step.to.level != step.before.level:
        return "climb"
    if battle_map.closed_doors_between(step.before, step.to):
        return "door"
    straight = step.to.x == step.before.x or step.to.y == step.before.y
    cost = battle_map.paths.step_cost(step.before, step.to)
    return "vault" if straight and cost == battle_map.rules.vault_cost else "walk"


def test_the_cover_shown_for_a_tile_is_the_cover_it_gives() -> None:
    arrived: Counter[str] = Counter()
    for seed in range(4):
        dice = Dice(seed, "map")
        fight = Battle(replace(new_battle(seed), max_turns=8))
        while not fight.ended:
            for soldier in fight.living("soldiers") * 2:
                choices = choices_for(fight, soldier)
                by_part: defaultdict[str, list[Step]] = defaultdict(list)
                for step in choices.steps:
                    by_part[last_part(fight.map, step)].append(step)
                part = sorted(by_part)[dice.roll(0, len(by_part) - 1)]
                step = by_part[part][dice.roll(0, len(by_part[part]) - 1)]
                fight.submit(Move(soldier.id, path_to(choices, step.to)))
                # An alien that nobody saw may have stopped the soldier.
                if soldier.position == step.to:
                    assert fight.map.cover_around(step.to) == step.cover
                    arrived[part] += 1
            fight.submit(EndTurn())
            fight.submit(EndTurn())
    assert min(arrived[part] for part in ("climb", "door", "vault", "walk")) >= 5


def test_a_battle_ends_when_the_last_alien_dies_on_its_way() -> None:
    for seed in range(20):
        fight = battle(
            field(),
            unit(1, "soldiers", ground(0, 5), aim=200, sight=8),
            unit(2, "aliens", ground(11, 5), hp=1, sight=2),
            seed=seed,
        )
        game = Game(1, fight)
        game.give(Overwatch(1))
        # The game asks its bot for orders until the aliens' turn is over.
        update = game.give(EndTurn())
        if UnitKilled(2, 1) in fight.events:
            break
    else:
        pytest.fail("The soldier never hit.")
    assert update.over
    assert fight.events[-2:] == [UnitKilled(2, 1), BattleEnded("soldiers", "eliminated", 1)]
    given = [event.order for event in fight.events if isinstance(event, OrderGiven)]
    assert isinstance(given[-1], Move)
    steps = tuple(event.to for event in fight.events if isinstance(event, UnitMoved))
    assert steps == given[-1].path[: len(steps)]
    assert len(steps) < len(given[-1].path)
    assert fight.active == "aliens"


def replay_with_questions(fight: Battle) -> Battle:
    """Give the same orders again, but ask before each one what everybody could do."""
    again = Battle(fight.setup)
    for event in fight.events:
        if isinstance(event, OrderGiven):
            for each in again.units.values():
                choices_for(again, each)
            for side, temper in product(SIDES, (CAREFUL, HUNTER)):
                Bot(again.setup, side, temper).next_order(view_for(again, side))
            again.submit(event.order, event.why)
    return again


def test_asking_what_could_be_done_changes_nothing() -> None:
    fight = play(new_battle(37))
    assert replay_with_questions(fight).events == fight.events


def test_asking_does_not_keep_an_old_view_from_before_a_wall_broke() -> None:
    # With an enemy in view, a bot looks at the map from every tile it could walk to.
    walls = [wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12)]
    fight = battle(
        field(*walls),
        replace(unit(1, "soldiers", ground(2, 5)), grenades=()),
        unit(2, "soldiers", ground(0, 9)),
        unit(3, "aliens", ground(1, 0)),
        unit(4, "aliens", ground(9, 6)),
    )
    fight.submit(ThrowGrenade(2, ground(4, 6)))
    fight.submit(Move(1, (ground(3, 6),)))
    assert replay_with_questions(fight).events == fight.events


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("seed", range(3))
def test_what_a_side_is_told_is_enough_to_follow_the_battle(seed: int, side: Side) -> None:
    fight = Battle(new_battle(seed))
    tempers = {"soldiers": CAREFUL, "aliens": HUNTER}
    bots = {each: Bot(fight.setup, each, tempers[each]) for each in SIDES}
    # Where the units are that the side knows about, and what health they have.
    places: dict[int, Position] = {}
    health: dict[int, int] = {}
    read = seen = 0
    while True:
        for event in fight.known[side][read:]:
            match event:
                case TeamBriefed():
                    places = {each.id: each.position for each in event.units}
                    health = {each.id: each.hp for each in event.units}
                case EnemySighted():
                    places[event.unit.id] = event.unit.position
                    health[event.unit.id] = event.hp
                case UnitMoved():
                    places[event.unit] = event.to
                case UnitDamaged():
                    health[event.unit] = event.hp
                case UnitLost() | UnitKilled():
                    del places[event.unit], health[event.unit]
                case _:
                    pass
        read = len(fight.known[side])
        in_view = [fight.units[enemy] for enemy in fight.spotted[side]]
        there = [*fight.living(side), *in_view]
        assert places == {each.id: each.position for each in there}
        assert health == {each.id: each.hp for each in there}
        seen += len(in_view)
        if fight.ended:
            break
        bots[fight.active].give_order(fight)
    assert seen
