"""Simple computer-controlled squads.

A bot sees only what its side knows: its own units, the enemies in view and
where enemies were last seen. It never uses chance, so the same situation
always gets the same order.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from xpired.battle import (
    ACTIONS_PER_TURN,
    GRENADE_DAMAGE,
    GRENADE_RADIUS_SQUARED,
    GRENADE_RANGE,
    Battle,
    Unit,
    blast_tiles,
    shot_odds,
)
from xpired.events import (
    BattleStarted,
    EndTurn,
    Move,
    Order,
    Overwatch,
    Reload,
    Shoot,
    Side,
    ThrowGrenade,
    other_side,
)
from xpired.grid import HIGH, BattleMap, Position, distance_squared
from xpired.scenario import starting_area

# A grenade is worth it for two hits, one kill, or when no shot is any good.
WORTH_A_GRENADE = 2
POOR_SHOT = 45


@dataclass(frozen=True, slots=True)
class Temper:
    """How a squad behaves.

    `caution` is how much a point of the enemy's hit chance matters compared
    with a point of its own, in percent. A squad that `creeps` moves once and
    then goes on overwatch. Otherwise it uses both actions to close in.
    """

    caution: int
    creeps: bool
    lowest_shot: int = 25
    move_gain: int = 10


CAREFUL = Temper(caution=80, creeps=True)
HUNTER = Temper(caution=40, creeps=False)


@dataclass(frozen=True, slots=True)
class View:
    """Everything one side knows."""

    side: Side
    map: BattleMap
    sight: frozenset[Position]
    units: tuple[Unit, ...]
    enemies: tuple[Unit, ...]
    last_known: tuple[Position, ...]


def view_for(battle: Battle, side: Side) -> View:
    return View(
        side=side,
        map=battle.map,
        sight=battle.sight[side],
        units=tuple(battle.living(side)),
        enemies=tuple(battle.units[enemy] for enemy in sorted(battle.spotted[side])),
        last_known=tuple(tile for _, tile in sorted(battle.last_known[side].items())),
    )


class Bot:
    def __init__(self, setup: BattleStarted, side: Side, temper: Temper) -> None:
        self.side: Side = side
        self.temper = temper
        width, height = setup.map.width, setup.map.height
        middle = (width // 2, height // 2)
        corners = ((3, 3), (width - 4, 3), (width - 4, height - 4), (3, height - 4))
        self._search = [starting_area(other_side(side))]
        self._search += [Position(x, y, 0) for x, y in (middle, *corners)]
        self._searched = 0

    def next_order(self, view: View) -> tuple[Order, str]:
        for unit in view.units:
            if unit.actions:
                return self._order_for(unit, view)
        return EndTurn(), "Everyone has acted"

    def _order_for(self, unit: Unit, view: View) -> tuple[Order, str]:
        if unit.ammo == 0:
            return Reload(unit.id), "Out of ammunition"
        if not view.enemies:
            return self._advance(unit, view)
        shots = [
            (
                shot_odds(view.map, unit.setup.aim, unit.position, enemy.position).chance,
                enemy,
            )
            for enemy in view.enemies
            if enemy.position in view.map.visible_from(unit.position, unit.setup.sight)
        ]
        chance, target = max(shots, key=lambda s: (s[0], -s[1].hp, -s[1].id), default=(0, None))
        grenade = self._grenade(unit, view, chance)
        if grenade:
            return grenade
        if unit.actions == ACTIONS_PER_TURN:
            move = self._better_tile(unit, view)
            if move:
                return move
        if target and chance >= self.temper.lowest_shot:
            return Shoot(unit.id, target.id), f"Best shot available, {chance}%"
        return Overwatch(unit.id), "No good shot, waiting for one"

    def _grenade(self, unit: Unit, view: View, chance: int) -> tuple[Order, str] | None:
        if not unit.grenades:
            return None
        friends = {friend.position for friend in view.units}
        best: tuple[int, Position] | None = None
        for enemy in view.enemies:
            at = enemy.position
            if distance_squared(unit.position, at) > GRENADE_RANGE**2 or at not in view.sight:
                continue
            blast = blast_tiles(view.map, at, GRENADE_RADIUS_SQUARED)
            if friends & blast:
                continue
            caught = [other for other in view.enemies if other.position in blast]
            kills = sum(other.hp <= GRENADE_DAMAGE for other in caught)
            value = len(caught) + kills
            if (value >= WORTH_A_GRENADE or chance < POOR_SHOT) and (
                best is None or value > best[0]
            ):
                best = (value, at)
        if best is None:
            return None
        return ThrowGrenade(unit.id, best[1]), "A grenade beats any shot from here"

    def _better_tile(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        reach = view.map.reach(unit.position, unit.setup.speed, _occupied(unit, view))
        stay = self._value(unit, unit.position, view)
        best_value, best_tile = stay[0], unit.position
        best_chance = stay[1]
        for tile in sorted(reach):
            value, chance = self._value(unit, tile, view)
            if value > best_value:
                best_value, best_tile, best_chance = value, tile, chance
        if best_value < stay[0] + self.temper.move_gain:
            return None
        why = f"Better position, {best_chance}% shot from there"
        return Move(unit.id, _path(reach, best_tile)), why

    def _value(self, unit: Unit, tile: Position, view: View) -> tuple[int, int]:
        """Score a tile by the best shot from it and the worst shot at it."""
        seen = view.map.visible_from(tile, unit.setup.sight)
        shot = danger = 0
        for enemy in view.enemies:
            if enemy.position in seen:
                odds = shot_odds(view.map, unit.setup.aim, tile, enemy.position)
                shot = max(shot, odds.chance)
            if tile in view.map.visible_from(enemy.position, enemy.setup.sight):
                odds = shot_odds(view.map, enemy.setup.aim, enemy.position, tile)
                danger = max(danger, odds.chance)
        return shot - danger * self.temper.caution // 100, shot

    def _advance(self, unit: Unit, view: View) -> tuple[Order, str]:
        if self.temper.creeps and unit.actions == 1:
            return Overwatch(unit.id), "Covering the others"
        goal, why = self._goal(unit, view)
        to_goal = view.map.reach(goal)
        reach = view.map.reach(unit.position, unit.setup.speed, _occupied(unit, view))

        def score(tile: Position) -> tuple[int, Position]:
            height, _ = view.map.cover(tile, goal)
            return to_goal[tile][0] - (3 if height == HIGH else 2 if height else 0), tile

        best = min(
            (tile for tile in reach if tile in to_goal),
            key=score,
            default=unit.position,
        )
        if best == unit.position:
            return Overwatch(unit.id), "Holding this position"
        return Move(unit.id, _path(reach, best)), why

    def _goal(self, unit: Unit, view: View) -> tuple[Position, str]:
        if view.last_known:
            nearest = min(
                view.last_known,
                key=lambda tile: (distance_squared(unit.position, tile), tile),
            )
            return nearest, "Heading for an enemy's last known position"
        while self._search[self._searched] in view.sight or not view.map.standable(
            self._search[self._searched]
        ):
            self._searched = (self._searched + 1) % len(self._search)
            if self._searched == 0:
                break
        return self._search[self._searched], "Searching for the enemy"


def _occupied(unit: Unit, view: View) -> frozenset[Position]:
    others = (*view.units, *view.enemies)
    return frozenset(other.position for other in others if other.id != unit.id)


def _path(
    reach: dict[Position, tuple[int, Position | None]], end: Position
) -> tuple[Position, ...]:
    def backwards() -> Iterator[Position]:
        tile = end
        while (before := reach[tile][1]) is not None:
            yield tile
            tile = before

    return tuple(reversed(list(backwards())))


def play(setup: BattleStarted) -> Battle:
    """Let two bots fight a battle to the end."""
    battle = Battle(setup)
    bots = {
        "soldiers": Bot(setup, "soldiers", CAREFUL),
        "aliens": Bot(setup, "aliens", HUNTER),
    }
    while not battle.ended:
        order, why = bots[battle.active].next_order(view_for(battle, battle.active))
        battle.submit(order, why)
    return battle
