"""Battles a person plays against the computer.

The person commands the soldiers and gets only what the soldiers know. A game is
saved after every order, and its save is an ordinary recording. Loading one runs
its orders again, so a loaded battle continues exactly as it would have.

In Rust, the `SimMediator` does all this. docs/architecture.md#who-is-who has both side by side.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from xpired import codec
from xpired.battle import (
    Battle,
    Unit,
    broken_by,
    can_throw,
    critical_chance,
    first_difference,
    hurt_by,
    replay,
    shot_odds,
)
from xpired.bots import HUNTER, Bot
from xpired.events import (
    FORMAT,
    BattleStarted,
    Event,
    Grenade,
    Order,
    Side,
    ThrowGrenade,
    other_side,
)
from xpired.map_data import DIRECTIONS, Position, distance_squared
from xpired.scenario import new_battle

PLAYER: Side = "soldiers"


class GameError(ValueError):
    """A game cannot be loaded, or cannot do what was asked."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Step:
    """A tile a unit can reach with one action. Follow `before` back to the unit to get the path.

    `cover` is what somebody there has to the north, east, south and west.
    """

    to: Position
    before: Position
    cost: int
    cover: tuple[int, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ShotChoice:
    target: int
    chance: int
    critical: int
    cover: int
    flanked: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class UnitChoices:
    """Everything a unit can do now.

    `throws` are the tiles it can throw a grenade at, and `doors` the IDs of the doors it can use
    from where it stands.
    """

    unit: int
    actions: int
    ammo: int
    grenades: tuple[Grenade, ...]
    steps: tuple[Step, ...]
    shots: tuple[ShotChoice, ...]
    throws: tuple[Position, ...]
    overwatch: bool
    reload: bool
    doors: tuple[int, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Blast:
    """What a grenade would do, as far as the side that throws it knows.

    `tiles` is everywhere people would be hurt, on any level, after the walls have broken. `units`
    is who stands there, friends and enemies alike. `buildings` are the numbers of those that this
    throw would bring to the point of collapse. Those that are about to collapse already are left
    out.
    """

    tiles: tuple[Position, ...]
    units: tuple[int, ...]
    buildings: tuple[int, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class PlayerUpdate:
    """What the viewer gets when a person starts or loads a game, or gives an order.

    `events` is what the soldiers have just learned, and `choices` is what they can do now.
    """

    game: int
    events: tuple[Event, ...]
    choices: tuple[UnitChoices, ...]
    over: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class GameSummary:
    """One line in the list of saved games.

    `playable` is False for a save in another format. `saved_at` is in UTC.
    """

    game: int
    map: str
    turn: int
    over: bool
    winner: Side | None
    playable: bool
    saved_at: str


def choices_for(battle: Battle, unit: Unit) -> UnitChoices:
    ready = unit.actions > 0
    reach = battle.map.paths.reach(unit.position, unit.setup.speed, battle.occupied(unit.side))
    return UnitChoices(
        unit=unit.id,
        actions=unit.actions,
        ammo=unit.ammo,
        grenades=unit.grenades,
        steps=tuple(
            Step(to=tile, before=before, cost=cost, cover=_cover_after(battle, before, tile))
            for tile, (cost, before) in sorted(reach.items())
            if ready and before
        ),
        shots=tuple(_shots(battle, unit)) if unit.can_fire else (),
        throws=tuple(
            tile
            for tile in sorted(battle.sight[unit.side])
            if ready
            and unit.grenades
            and distance_squared(unit.position, tile) <= unit.grenades[0].reach ** 2
            and can_throw(battle.map, unit.position, tile)
        ),
        overwatch=unit.can_fire,
        reload=ready and unit.ammo < unit.setup.weapon.clip,
        doors=tuple(
            door
            for door in battle.map.doors_beside(unit.position)
            if ready and battle.can_use_door(unit, door)
        ),
    )


def blast_of(battle: Battle, throw: ThrowGrenade) -> Blast:
    battle.check(throw)
    unit = battle.units[throw.unit]
    tiles = hurt_by(battle.map, unit.position, throw.at, unit.grenades[0], battle.map.floors)
    enemies = [battle.units[enemy] for enemy in battle.spotted[unit.side]]
    known = [*battle.living(unit.side), *(enemy for enemy in enemies if enemy.alive)]
    broken = broken_by(battle.map, unit.position, throw.at, unit.grenades[0])
    return Blast(
        tiles=tuple(sorted(tiles)),
        units=tuple(sorted(each.id for each in known if each.position in tiles)),
        buildings=tuple(
            number
            for number, building in battle.map.structures.items()
            if number not in battle.collapsing
            and len(set(building.supports) & battle.map.obstacles.keys() - set(broken))
            < building.needs
        ),
    )


def _cover_after(battle: Battle, before: Position, tile: Position) -> tuple[int, ...]:
    """Return the cover around a tile for a unit that comes from the one before it.

    A door it came through stays open, so that one protects nobody.
    """
    cover = battle.map.cover_around(tile)
    if not battle.map.closed_doors_between(before, tile):
        return cover
    way_back = (before.x - tile.x, before.y - tile.y)
    return tuple(0 if side == way_back else on for side, on in zip(DIRECTIONS, cover, strict=True))


def _shots(battle: Battle, unit: Unit) -> list[ShotChoice]:
    choices: list[ShotChoice] = []
    for enemy in sorted(battle.spotted[unit.side]):
        target = battle.units[enemy]
        if battle.can_target(unit, target):
            odds = shot_odds(battle.map, unit.setup, unit.position, target.position)
            choices.append(
                ShotChoice(
                    target=enemy,
                    chance=odds.chance,
                    critical=critical_chance(battle.setup.rules, unit.setup, odds),
                    cover=odds.cover,
                    flanked=odds.flanked,
                )
            )
    return choices


class Game:
    def __init__(self, number: int, battle: Battle) -> None:
        self.battle = battle
        self._number = number
        self._bot = Bot(battle.setup, other_side(PLAYER), HUNTER)

    def update(self, start: int = 0) -> PlayerUpdate:
        """Return what the player learned, and what they can do now.

        `start` is how many events the viewer has already, and those are left out.
        """
        battle = self.battle
        over = battle.ended is not None
        return PlayerUpdate(
            game=self._number,
            events=tuple(battle.known[PLAYER][start:]),
            choices=() if over else tuple(choices_for(battle, u) for u in battle.living(PLAYER)),
            over=over,
        )

    def give(self, order: Order) -> PlayerUpdate:
        """Carry out an order, and let the aliens move if it ended the turn."""
        start = len(self.battle.known[PLAYER])
        self.battle.submit(order)
        while not self.battle.ended and self.battle.active != PLAYER:
            self._bot.give_order(self.battle)
        return self.update(start)


class Games:
    """All games in a folder of saves, and the ones that are open in memory.

    The server answers each request in a thread of its own, so two of them can be in here at the
    same time, for example from two tabs of a browser. Without a lock, both could change the same
    battle half way through each other. So every public method takes `_lock` first, and whoever
    comes second waits.

    A method with an underscore expects that its caller has the lock already. It MUST NOT take it
    again: a `Lock` does not know who holds it, so the thread would wait for itself forever.
    """

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._open: dict[int, Game] = {}
        self._lock = Lock()

    def start(self, seed: int) -> PlayerUpdate:
        with self._lock:
            return self._start(new_battle(seed))

    def start_again(self, number: int) -> PlayerUpdate:
        with self._lock:
            return self._start(self._find(number).battle.setup)

    def _start(self, setup: BattleStarted) -> PlayerUpdate:
        number = max(self._saves(), default=0) + 1
        game = self._open[number] = Game(number, Battle(setup))
        self._save(number, game)
        return game.update()

    def load(self, number: int) -> PlayerUpdate:
        with self._lock:
            return self._find(number).update()

    def give(self, number: int, order: Order) -> PlayerUpdate:
        with self._lock:
            game = self._find(number)
            update = game.give(order)
            self._save(number, game)
            return update

    def preview(self, number: int, throw: ThrowGrenade) -> Blast:
        with self._lock:
            return blast_of(self._find(number).battle, throw)

    def recording(self, number: int) -> str:
        with self._lock:
            battle = self._find(number).battle
            # It gives everything away, so the battle has to be over.
            if not battle.ended:
                raise GameError("The full recording is ready when the battle is over.")
            return codec.to_lines(battle.events)

    def list(self) -> list[GameSummary]:
        with self._lock:
            found = [_summary(number, path) for number, path in self._saves().items()]
        # The one that was saved last comes first, and then the one with the highest number.
        return sorted(found, key=lambda game: (game.saved_at, game.game), reverse=True)

    def _saves(self) -> dict[int, Path]:
        paths = self._folder.glob("*.jsonl")
        return {int(path.stem): path for path in paths if path.stem.isdecimal()}

    def _find(self, number: int) -> Game:
        """Return a game, and load it from its file if it is not open yet."""
        if number not in self._open:
            path = self._saves().get(number)
            if path is None:
                raise KeyError(number)
            self._open[number] = Game(number, _load(path))
        return self._open[number]

    def _save(self, number: int, game: Game) -> None:
        path = self._folder / f"{number}.jsonl"
        # Write another file and then put it in place of the old one, which happens in one step. So
        # a crash cannot leave half a save.
        unfinished = path.with_suffix(".tmp")
        codec.save(unfinished, game.battle.events)
        unfinished.replace(path)


def _load(path: Path) -> Battle:
    """Play the orders of a save again.

    It is refused if that gives other events than those in the file. The rules have changed then.
    """
    refusal = "This save was made with different rules and cannot be continued."
    try:
        events = codec.load(path)
        battle = replay(events)
    except ValueError as error:
        raise GameError(refusal) from error
    if first_difference(events, battle.events) is not None:
        raise GameError(refusal)
    return battle


def _summary(number: int, path: Path) -> GameSummary:
    """Read what the list shows from a save, without playing it.

    Only three of its lines are parsed: the first, the last and the last one that starts a turn.
    That one is found by how its text starts. This works because `codec.to_lines` writes the type
    first and no spaces.
    """
    lines = codec.lines_of(path.read_text(encoding="utf-8"))
    setup = json.loads(lines[0])
    last = json.loads(lines[-1])
    turn = next(line for line in reversed(lines) if line.startswith('{"type":"turn_started"'))
    over = last["type"] == "battle_ended"
    return GameSummary(
        game=number,
        map=setup["map"]["name"],
        turn=json.loads(turn)["turn"],
        over=over,
        winner=last["winner"] if over else None,
        playable=setup["format"] == FORMAT,
        saved_at=datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
    )
