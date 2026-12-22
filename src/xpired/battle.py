"""The rules of a battle. Orders go in, events come out.

The same setup and orders always produce the same events. Nothing here draws
anything or decides what a unit should do.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from math import isqrt

from xpired.dice import Dice
from xpired.events import (
    FORMAT,
    SIDES,
    BattleEnded,
    BattleStarted,
    EndReason,
    EndTurn,
    Event,
    GrenadeExploded,
    Move,
    ObstacleDamaged,
    Order,
    OrderGiven,
    Overwatch,
    OverwatchSet,
    Reload,
    Reloaded,
    Shoot,
    ShooterRevealed,
    ShotFired,
    ShotResult,
    Side,
    SightChanged,
    ThrowGrenade,
    TurnStarted,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UnitSetup,
    UnitSpotted,
    other_side,
)
from xpired.grid import HIGH, LOW, BattleMap, Position, distance_squared

ACTIONS_PER_TURN = 2
COVER_PENALTY = {0: 0, LOW: 20, HIGH: 40}
HEIGHT_BONUS = 15
CLOSE_RANGE = 5
CLOSE_BONUS = 5
LOWEST_CHANCE = 5
HIGHEST_CHANCE = 95
FLANK_CRITICAL_BONUS = 40
CRITICAL_DAMAGE = 2
GRENADE_RANGE = 7
GRENADE_RADIUS_SQUARED = 4
GRENADE_DAMAGE = 3
GRENADE_WALL_RADIUS_SQUARED = 2
GRENADE_WALL_DAMAGE = 8


class IllegalOrderError(ValueError):
    """The rules do not allow this order right now."""


@dataclass(slots=True)
class Unit:
    setup: UnitSetup
    position: Position
    hp: int
    ammo: int
    grenades: int
    actions: int = 0
    overwatch: bool = False

    @property
    def id(self) -> int:
        return self.setup.id

    @property
    def side(self) -> Side:
        return self.setup.side

    @property
    def alive(self) -> bool:
        return self.hp > 0


@dataclass(frozen=True, slots=True)
class ShotOdds:
    chance: int
    cover: int
    cover_owner: int | None
    flanked: bool


def shot_odds(
    battle_map: BattleMap,
    aim: int,
    start: Position,
    target: Position,
    *,
    reaction: bool = False,
) -> ShotOdds:
    """Work out the chance to hit between two tiles, ignoring whether the shooter can see."""
    height, owner = battle_map.cover(target, start)
    distance = isqrt(distance_squared(start, target))
    chance = aim - COVER_PENALTY[height]
    chance += CLOSE_BONUS * max(0, CLOSE_RANGE - distance)
    if start.level > target.level:
        chance += HEIGHT_BONUS
    if reaction:
        chance = chance * 7 // 10
    chance = max(LOWEST_CHANCE, min(HIGHEST_CHANCE, chance))
    return ShotOdds(chance, height, owner, flanked=height == 0)


def blast_tiles(battle_map: BattleMap, center: Position, limit: int) -> set[Position]:
    reach = isqrt(limit)
    return {
        tile
        for dy in range(-reach, reach + 1)
        for dx in range(-reach, reach + 1)
        if dx * dx + dy * dy <= limit
        and (tile := Position(center.x + dx, center.y + dy, center.level)) in battle_map.floors
    }


class Battle:
    def __init__(self, setup: BattleStarted) -> None:
        if setup.format != FORMAT:
            raise ValueError(f"This engine reads format {FORMAT}, not {setup.format}.")
        self.setup = setup
        self.map = BattleMap(setup.map)
        self.units = {
            unit.id: Unit(unit, unit.position, unit.hp, unit.clip, unit.grenades)
            for unit in sorted(setup.units, key=lambda unit: unit.id)
        }
        self._check_setup()
        self.turn = 1
        self.active: Side = SIDES[0]
        self.ended: BattleEnded | None = None
        self.events: list[Event] = [setup]
        self.sight: dict[Side, frozenset[Position]] = {side: frozenset() for side in SIDES}
        self.spotted: dict[Side, set[int]] = {side: set() for side in SIDES}
        self.last_known: dict[Side, dict[int, Position]] = {side: {} for side in SIDES}
        self._dice = Dice(setup.seed)
        self._start_turn()
        self._refresh_sight()

    def _check_setup(self) -> None:
        positions = [unit.position for unit in self.units.values()]
        if len(self.units) != len(self.setup.units) or len(set(positions)) != len(positions):
            raise ValueError("Every unit needs its own ID and its own tile.")
        for unit in self.units.values():
            if not self.map.standable(unit.position):
                raise ValueError(f"{unit.setup.name} cannot stand at {tuple(unit.position)}.")
        if {unit.side for unit in self.units.values()} != set(SIDES):
            raise ValueError("Both sides need at least one unit.")

    # Questions

    def living(self, side: Side) -> list[Unit]:
        return [unit for unit in self.units.values() if unit.side == side and unit.alive]

    def unit_at(self, tile: Position) -> Unit | None:
        return next((u for u in self.units.values() if u.alive and u.position == tile), None)

    def can_target(self, unit: Unit, target: Unit) -> bool:
        """Say whether a unit has its own view of an enemy. A shot needs one."""
        return target.position in self.map.visible_from(unit.position, unit.setup.sight)

    # Orders

    def submit(self, order: Order, why: str = "") -> list[Event]:
        """Carry out an order and return what happened. An illegal order changes nothing."""
        if self.ended:
            raise IllegalOrderError("The battle is over.")
        self._check(order)
        start = len(self.events)
        self.events.append(OrderGiven(self.active, order, why))
        match order:
            case Move():
                self._move(self.units[order.unit], order.path)
            case Shoot():
                unit = self.units[order.unit]
                unit.actions = 0
                self._fire(unit, self.units[order.target])
            case ThrowGrenade():
                self._throw(self.units[order.unit], order.at)
            case Overwatch():
                unit = self.units[order.unit]
                unit.actions = 0
                unit.overwatch = True
                self.events.append(OverwatchSet(unit.id))
            case Reload():
                unit = self.units[order.unit]
                unit.actions -= 1
                unit.ammo = unit.setup.clip
                self.events.append(Reloaded(unit.id))
            case EndTurn():
                self._end_turn()
        return self.events[start:]

    def _check(self, order: Order) -> None:
        if isinstance(order, EndTurn):
            return
        unit = self.units.get(order.unit)
        if unit is None or not unit.alive or unit.side != self.active:
            raise IllegalOrderError(f"Unit {order.unit} cannot take orders now.")
        if unit.actions < 1:
            raise IllegalOrderError(f"{unit.setup.name} has no actions left.")
        match order:
            case Move():
                self._check_path(unit, order.path)
            case Shoot():
                self._check_shot(unit, order.target)
            case ThrowGrenade():
                self._check_throw(unit, order.at)
            case Overwatch():
                self._check_loaded(unit)
            case Reload():
                if unit.ammo == unit.setup.clip:
                    raise IllegalOrderError(f"{unit.setup.name} is already loaded.")

    def _check_loaded(self, unit: Unit) -> None:
        if unit.ammo < 1:
            raise IllegalOrderError(f"{unit.setup.name} is out of ammunition.")

    def _check_shot(self, unit: Unit, target_id: int) -> None:
        target = self.units.get(target_id)
        if target is None or not target.alive or target.side == unit.side:
            raise IllegalOrderError(f"Unit {target_id} is not a living enemy.")
        self._check_loaded(unit)
        if not self.can_target(unit, target):
            raise IllegalOrderError(f"{unit.setup.name} cannot see {target.setup.name}.")

    def _check_throw(self, unit: Unit, at: Position) -> None:
        if unit.grenades < 1:
            raise IllegalOrderError(f"{unit.setup.name} has no grenades.")
        if distance_squared(unit.position, at) > GRENADE_RANGE**2:
            raise IllegalOrderError("That tile is too far to throw to.")
        if at not in self.sight[unit.side]:
            raise IllegalOrderError("Nobody on this side can see that tile.")

    def _check_path(self, unit: Unit, path: tuple[Position, ...]) -> None:
        if not path:
            raise IllegalOrderError("A move needs at least one step.")
        total = 0
        tile = unit.position
        # Only units this side knows about count here. An unseen one stops the move instead.
        occupied = {friend.position for friend in self.living(unit.side)}
        occupied |= {self.units[enemy].position for enemy in self.spotted[unit.side]}
        for step in path:
            cost = self.map.step_cost(tile, step)
            if cost is None:
                raise IllegalOrderError(f"There is no way from {tuple(tile)} to {tuple(step)}.")
            if step in occupied:
                raise IllegalOrderError(f"Somebody is standing at {tuple(step)}.")
            total += cost
            tile = step
        if total > unit.setup.speed:
            raise IllegalOrderError(
                f"That path costs {total}, but the limit is {unit.setup.speed}."
            )

    # Carrying out orders

    def _move(self, unit: Unit, path: tuple[Position, ...]) -> None:
        unit.actions -= 1
        for step in path:
            if self.unit_at(step):
                return
            unit.position = step
            self.events.append(UnitMoved(unit.id, step))
            self._refresh_sight()
            for watcher in self.living(other_side(unit.side)):
                if watcher.overwatch and self.can_target(watcher, unit):
                    watcher.overwatch = False
                    self._fire(watcher, unit, reaction=True)
                    if self.ended or not unit.alive:
                        return

    def _fire(self, unit: Unit, target: Unit, *, reaction: bool = False) -> None:
        unit.ammo -= 1
        odds = shot_odds(
            self.map, unit.setup.aim, unit.position, target.position, reaction=reaction
        )
        line = self.map.sight_line(unit.position, target.position)
        start, end = line or (unit.position, target.position)
        roll = self._dice.roll(1, 100)
        result: ShotResult = "miss"
        if roll <= odds.chance:
            critical = unit.setup.critical + (FLANK_CRITICAL_BONUS if odds.flanked else 0)
            lands_critical = not reaction and self._dice.roll(1, 100) <= critical
            result = "critical" if lands_critical else "hit"
        elif roll <= odds.chance + COVER_PENALTY[odds.cover]:
            result = "cover"
        self.events.append(
            ShotFired(
                unit=unit.id,
                target=target.id,
                start=start,
                end=end,
                reaction=reaction,
                chance=odds.chance,
                cover=odds.cover,
                flanked=odds.flanked,
                roll=roll,
                result=result,
            )
        )
        self._reveal(unit)
        if result == "miss":
            return
        damage = self._dice.roll(unit.setup.damage_low, unit.setup.damage_high)
        if result == "cover" and odds.cover_owner is not None:
            self._damage_obstacles([odds.cover_owner], damage)
            return
        self._hurt(target, damage + (CRITICAL_DAMAGE if result == "critical" else 0), unit)
        self._after_losses()

    def _reveal(self, shooter: Unit) -> None:
        enemy = other_side(shooter.side)
        if shooter.id not in self.spotted[enemy]:
            self.last_known[enemy][shooter.id] = shooter.position
            self.events.append(ShooterRevealed(enemy, shooter.id, shooter.position))

    def _throw(self, unit: Unit, at: Position) -> None:
        unit.actions = 0
        unit.grenades -= 1
        self.events.append(GrenadeExploded(unit.id, at))
        blast = blast_tiles(self.map, at, GRENADE_RADIUS_SQUARED)
        victims = [u for u in self.units.values() if u.alive and u.position in blast]
        inner = blast_tiles(self.map, at, GRENADE_WALL_RADIUS_SQUARED)
        self._damage_obstacles(self._obstacles_beside(inner), GRENADE_WALL_DAMAGE)
        for victim in victims:
            self._hurt(victim, GRENADE_DAMAGE, unit)
        self._after_losses()

    def _obstacles_beside(self, tiles: set[Position]) -> list[int]:
        def touches(x: int, y: int, level: int) -> bool:
            return Position(x, y, level) in tiles

        return [
            obstacle.id
            for obstacle in self.map.obstacles.values()
            if any(
                touches(edge.x, edge.y, edge.level)
                or touches(edge.x - (edge.axis == 0), edge.y - (edge.axis == 1), edge.level)
                for edge in obstacle.edges
            )
        ]

    def _damage_obstacles(self, obstacles: Iterable[int], amount: int) -> None:
        destroyed = False
        for obstacle in obstacles:
            left = self.map.damage(obstacle, amount)
            destroyed = destroyed or left == 0
            self.events.append(ObstacleDamaged(obstacle, amount, left))
        if destroyed:
            self._refresh_sight()

    def _hurt(self, unit: Unit, amount: int, by: Unit) -> None:
        unit.hp = max(0, unit.hp - amount)
        self.events.append(UnitDamaged(unit.id, amount, unit.hp))
        if not unit.alive:
            unit.actions = 0
            unit.overwatch = False
            self.events.append(UnitKilled(unit.id, by.id))
            for side in SIDES:
                self.spotted[side].discard(unit.id)
                self.last_known[side].pop(unit.id, None)

    def _after_losses(self) -> None:
        left: list[Side] = [side for side in SIDES if self.living(side)]
        if len(left) < len(SIDES):
            self._end(left[0] if left else None, "eliminated")
        else:
            self._refresh_sight()

    # Turns and sight

    def _start_turn(self) -> None:
        self.events.append(TurnStarted(self.turn, self.active))
        for unit in self.living(self.active):
            unit.actions = ACTIONS_PER_TURN
            unit.overwatch = False

    def _end_turn(self) -> None:
        for unit in self.living(self.active):
            unit.actions = 0
        if self.active == SIDES[-1]:
            if self.turn == self.setup.max_turns:
                self._end(None, "turn_limit")
                return
            self.turn += 1
        self.active = other_side(self.active)
        self._start_turn()

    def _end(self, winner: Side | None, reason: EndReason) -> None:
        self.ended = BattleEnded(winner, reason, self.turn)
        self.events.append(self.ended)

    def _refresh_sight(self) -> None:
        for side in SIDES:
            views = [
                self.map.visible_from(unit.position, unit.setup.sight) for unit in self.living(side)
            ]
            now = frozenset[Position]().union(*views)
            before = self.sight[side]
            if now != before:
                self.sight[side] = now
                self.events.append(
                    SightChanged(side, self._numbers(now - before), self._numbers(before - now))
                )
            self._update_spotted(side)

    def _update_spotted(self, side: Side) -> None:
        spotted = self.spotted[side]
        known = self.last_known[side]
        for enemy in self.living(other_side(side)):
            if enemy.position in self.sight[side]:
                known[enemy.id] = enemy.position
                if enemy.id not in spotted:
                    spotted.add(enemy.id)
                    self.events.append(UnitSpotted(side, enemy.id))
            else:
                if enemy.id in spotted:
                    spotted.remove(enemy.id)
                    self.events.append(UnitLost(side, enemy.id))
                if known.get(enemy.id) in self.sight[side]:
                    del known[enemy.id]

    def _numbers(self, tiles: frozenset[Position]) -> tuple[int, ...]:
        width, height = self.map.width, self.map.height
        return tuple(sorted(x + width * (y + height * level) for x, y, level in tiles))


def replay(events: list[Event]) -> Battle:
    """Run a recorded battle again from its setup and orders."""
    if not events or not isinstance(events[0], BattleStarted):
        raise ValueError("A recording starts with a battle_started event.")
    battle = Battle(events[0])
    for event in events:
        if isinstance(event, OrderGiven):
            battle.submit(event.order, event.why)
    return battle


def first_difference(recorded: list[Event], replayed: list[Event]) -> int | None:
    """Return the index of the first event that differs, or None if there is none."""
    for index, (old, new) in enumerate(zip(recorded, replayed, strict=False)):
        if old != new:
            return index
    return None if len(recorded) == len(replayed) else min(len(recorded), len(replayed))
