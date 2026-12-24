"""Squads that the computer commands.

A bot sees only what its side knows: the map, its own units, the enemies in view and where it last
knew of the others. It never uses chance, so the same situation always gets the same order.

The sim engine in Rust has to choose the same. `engine/src/bots.rs` says for each function which of
several equally good choices it takes.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from xpired.battle import (
    Battle,
    ShotOdds,
    Unit,
    can_throw,
    has_shot,
    hurt_by,
    shot_odds,
)
from xpired.battle_map import BattleMap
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
    UnitSetup,
)
from xpired.map_data import Position, distance_squared

# A grenade is worth it for two hits, one kill, or when no shot is any good.
WORTH_A_GRENADE = 2
POOR_SHOT = 45

# What a rifle does on average. Weapons that hit harder are worth more than their hit chance.
TYPICAL_DAMAGE = 3

# How far a sniper lets the squad get ahead, in tiles, before giving up a shot to follow.
SNIPER_GAP = 5

# After this many turns, a unit without a good shot at the enemies in view moves closer. Before that
# it waits for one, and two squads that both wait would never finish.
PATIENCE = 15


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
    """What one side knows.

    The `Unit` of an enemy has more than that, such as its `ammo`. A bot MUST NOT read that.
    """

    side: Side
    turn: int
    map: BattleMap
    sight: frozenset[Position]
    units: tuple[Unit, ...]
    enemies: tuple[Unit, ...]
    last_known: tuple[Position, ...]
    last_seen: Mapping[Position, int]
    occupied: frozenset[Position]
    # Inside or on top of a building that is about to collapse.
    unsafe: frozenset[Position]

    @property
    def avoid(self) -> frozenset[Position]:
        return self.occupied | self.unsafe

    @property
    def held(self) -> frozenset[Position]:
        """Return where somebody was last known to stand in the way of a closed door."""
        return frozenset(
            tile
            for tile in self.last_known
            for door in self.map.obstacles.values()
            if door.swings_into == tile and door.id not in self.map.open_doors
        )


def view_for(battle: Battle, side: Side) -> View:
    return View(
        side=side,
        turn=battle.turn,
        map=battle.map,
        sight=battle.sight[side],
        units=tuple(battle.living(side)),
        enemies=tuple(battle.units[enemy] for enemy in sorted(battle.spotted[side])),
        last_known=tuple(tile for _, tile in sorted(battle.last_known[side].items())),
        last_seen=battle.last_seen[side],
        occupied=battle.occupied(side),
        unsafe=battle.unsafe(),
    )


def worth(shooter: UnitSetup, odds: ShotOdds) -> int:
    """Return the hit chance of a shot, scaled by how hard the weapon hits."""
    weapon = shooter.weapon
    return odds.chance * (weapon.damage_low + weapon.damage_high) // (2 * TYPICAL_DAMAGE)


class Bot:
    def __init__(self, setup: BattleStarted, side: Side, temper: Temper) -> None:
        self.side: Side = side
        self.temper = temper
        width, height = setup.map.width, setup.map.height
        middle = (width // 2, height // 2)
        corners = ((3, 3), (width - 4, 3), (width - 4, height - 4), (3, height - 4))
        # The enemy most likely starts straight across the map from this side.
        own = [unit.position for unit in setup.units if unit.side == side]
        across = (
            width - 1 - sum(tile.x for tile in own) // len(own),
            height - 1 - sum(tile.y for tile in own) // len(own),
        )
        self._search = [Position(x, y, 0) for x, y in (across, middle, *corners)]

    def give_order(self, battle: Battle) -> None:
        order, why = self.next_order(view_for(battle, self.side))
        battle.submit(order, why)

    def next_order(self, view: View) -> tuple[Order, str]:
        # Whoever breaks cover goes first, so that the others get better shots.
        for unit in sorted(view.units, key=lambda unit: not unit.setup.weapon.tears):
            choice = self._order_for(unit, view) if unit.actions else None
            if choice:
                return choice
        return EndTurn(), "Everyone has acted"

    def _order_for(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        """Choose an order, or None when the unit has nothing useful left to do."""
        if unit.position in view.unsafe and (way_out := self._leave(unit, view)):
            return way_out
        # Loading a weapon that never holds anything is not an order anybody can carry out.
        if unit.ammo == 0 and unit.setup.weapon.clip:
            return Reload(unit.id), "Out of ammunition"
        if not view.enemies:
            return self._advance(unit, view)
        shots = [
            (
                shot_odds(view.map, unit.setup, unit.position, enemy.position).chance,
                enemy,
            )
            for enemy in view.enemies
            if unit.can_fire and has_shot(view.map, unit.setup, unit.position, enemy.position)
        ]
        chance, target = max(shots, key=lambda s: (s[0], -s[1].hp, -s[1].id), default=(0, None))
        grenade = self._grenade(unit, view, chance)
        if grenade:
            return grenade
        all_actions = view.map.rules.actions_per_turn
        # A sniper who moves cannot fire. So it stays for a shot worth taking, and also while
        # no enemy in view can shoot at it.
        settled = unit.setup.weapon.actions == all_actions and (
            chance >= self.temper.lowest_shot
            or not any(
                has_shot(view.map, enemy.setup, enemy.position, unit.position)
                for enemy in view.enemies
            )
        )
        if unit.actions == all_actions and not settled:
            move = self._better_tile(unit, view)
            if move:
                return move
        if target and chance >= self.temper.lowest_shot:
            return Shoot(unit.id, target.id), f"Best shot available, {chance}%"
        if view.turn > PATIENCE and unit.actions == all_actions:
            return self._advance(unit, view)
        return self._wait(unit, "No good shot, waiting for one")

    def _leave(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        """Take the shortest way out of a building, or return None if there is no time for it."""
        speed = unit.setup.speed
        taken = view.occupied | view.held
        reach = view.map.paths.reach(unit.position, unit.actions * speed, taken)
        outside = [(cost, tile) for tile, (cost, _) in reach.items() if tile not in view.unsafe]
        if not outside:
            return None
        path = _path(reach, min(outside)[1])
        now = tuple(tile for tile in path if reach[tile][0] <= speed)
        # Climbing something can take more than one action has.
        return (Move(unit.id, now), "Getting out before the building collapses") if now else None

    def _wait(self, unit: Unit, why: str) -> tuple[Order, str] | None:
        return (Overwatch(unit.id), why) if unit.can_fire else None

    def _grenade(self, unit: Unit, view: View, chance: int) -> tuple[Order, str] | None:
        if not unit.grenades:
            return None
        grenade = unit.grenades[0]
        friends = {friend.position for friend in view.units}
        best: tuple[int, Position] | None = None
        for enemy in view.enemies:
            at = enemy.position
            if distance_squared(unit.position, at) > grenade.reach**2 or at not in view.sight:
                continue
            if not can_throw(view.map, unit.position, at):
                continue
            enemies = {other.position for other in view.enemies}
            hurt = hurt_by(view.map, at, grenade, friends | enemies)
            if friends & hurt:
                continue
            caught = [other for other in view.enemies if other.position in hurt]
            kills = sum(other.hp <= grenade.damage for other in caught)
            value = len(caught) + kills
            if (value >= WORTH_A_GRENADE or chance < POOR_SHOT) and (
                best is None or value > best[0]
            ):
                best = (value, at)
        if best is None:
            return None
        return ThrowGrenade(unit.id, best[1]), "A grenade beats any shot from here"

    def _better_tile(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        reach = view.map.paths.reach(unit.position, unit.setup.speed, view.avoid)
        stay = self._value(unit, unit.position, view)
        best_value, best_tile = stay[0], unit.position
        best_chance = stay[1]
        for tile in sorted(reach):
            value, chance = self._value(unit, tile, view)
            if value > best_value:
                best_value, best_tile, best_chance = value, tile, chance
        if best_value < stay[0] + self.temper.move_gain:
            return None
        path = _path(reach, best_tile)
        if _part_before_held_door(unit, path, view) != path:
            return None
        return Move(unit.id, path), f"Better position, {best_chance}% shot from there"

    def _value(self, unit: Unit, tile: Position, view: View) -> tuple[int, int]:
        """Score a tile by the best shot from it and the worst shot at it."""
        chance = shot = danger = 0
        for enemy in view.enemies:
            if has_shot(view.map, unit.setup, tile, enemy.position):
                odds = shot_odds(view.map, unit.setup, tile, enemy.position)
                chance = max(chance, odds.chance)
                shot = max(shot, worth(unit.setup, odds))
            if has_shot(view.map, enemy.setup, enemy.position, tile):
                odds = shot_odds(view.map, enemy.setup, enemy.position, tile)
                danger = max(danger, worth(enemy.setup, odds))
        all_actions = view.map.rules.actions_per_turn
        if tile != unit.position and unit.setup.weapon.actions == all_actions:
            # Moving means firing next turn instead of now, if the target is still there.
            shot //= 2
        return shot - danger * self.temper.caution // 100, chance

    def _advance(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        rules = view.map.rules
        slow = unit.setup.weapon.actions == rules.actions_per_turn
        if slow and self._keeps_up(unit, view):
            return self._wait(unit, "Covering the others from behind")
        if self.temper.creeps and unit.actions < rules.actions_per_turn and not slow:
            return self._wait(unit, "Covering the others")
        goal, why = self._goal(unit, view)
        to_goal = view.map.paths.reach(goal)
        reach = view.map.paths.reach(unit.position, unit.setup.speed, view.avoid)

        def score(tile: Position) -> tuple[int, Position]:
            cover, owner = view.map.cover(tile, goal)
            # Whoever hides behind a closed door still has to go through it. If it counted as much
            # as a wall, the bot would wait there forever.
            lasting = owner is None or not view.map.obstacles[owner].crossable
            high = cover >= rules.high_cover and lasting
            worth = 3 if high else 2 if cover >= rules.low_cover else 0
            return to_goal[tile][0] - worth, tile

        best = min(
            (tile for tile in reach if tile in to_goal),
            key=score,
            default=unit.position,
        )
        if best == unit.position:
            return self._wait(unit, "Holding this position")
        path = _path(reach, best)
        before = _part_before_held_door(unit, path, view)
        if before:
            return Move(unit.id, before), why
        # Whoever held the door may have left without anybody noticing.
        if unit.actions == rules.actions_per_turn:
            return Move(unit.id, path[:1]), "Trying the door"
        return self._wait(unit, "Waiting for whoever holds the door")

    @staticmethod
    def _keeps_up(unit: Unit, view: View) -> bool:
        """Say whether a sniper is close enough to somebody who scouts ahead."""
        return any(
            friend.setup.weapon.actions < view.map.rules.actions_per_turn
            and distance_squared(unit.position, friend.position) <= SNIPER_GAP**2
            for friend in view.units
        )

    def _goal(self, unit: Unit, view: View) -> tuple[Position, str]:
        if view.enemies:
            nearest = min(
                (enemy.position for enemy in view.enemies),
                key=lambda tile: (distance_squared(unit.position, tile), tile),
            )
            return nearest, "Closing in for a better shot"
        if view.last_known:
            nearest = min(
                view.last_known,
                key=lambda tile: (distance_squared(unit.position, tile), tile),
            )
            return nearest, "Heading for an enemy's last known position"
        search = [_open_tile_near(view.map, tile, unit.position) for tile in self._search]
        known = view.sight | view.last_seen.keys()
        goal = next((tile for tile in search if tile not in known), None)
        if goal is None:
            # Whoever is left hides somewhere else, maybe upstairs. Start with places nobody has
            # looked at, then the ones seen longest ago, and take the closest of them.
            ways = view.map.paths.reach(unit.position)
            unseen = (tile for tile in ways if tile not in view.sight)
            goal = min(
                unseen,
                key=lambda tile: (view.last_seen.get(tile, -1), ways[tile][0], tile),
                default=search[0],
            )
        return goal, "Searching for the enemy"


def _open_tile_near(battle_map: BattleMap, tile: Position, here: Position) -> Position:
    """Return the nearest open tile on the ground, or `here` when nobody can stand on any of it."""
    if battle_map.standable(tile):
        return tile
    ground = (t for t in battle_map.floors if t.level == 0 and battle_map.standable(t))
    return min(ground, key=lambda other: (distance_squared(tile, other), other), default=here)


def _path(
    reach: dict[Position, tuple[int, Position | None]], end: Position
) -> tuple[Position, ...]:
    def backwards() -> Iterator[Position]:
        tile = end
        while (before := reach[tile][1]) is not None:
            yield tile
            tile = before

    return tuple(reversed(list(backwards())))


def _part_before_held_door(
    unit: Unit, path: tuple[Position, ...], view: View
) -> tuple[Position, ...]:
    """Cut a path off in front of a door that somebody was last known to stand in the way of.

    A bot tries such a door once a turn and waits the rest of it. Whoever is behind it can still
    open it, because the door swings toward them.
    """
    here = unit.position
    for index, step in enumerate(path):
        doors = view.map.closed_doors_between(here, step)
        if not all(view.map.can_swing(door, view.last_known) for door in doors):
            return path[:index]
        here = step
    return path


def play(setup: BattleStarted) -> Battle:
    """Let two bots fight a battle to the end."""
    battle = Battle(setup)
    bots = {
        "soldiers": Bot(setup, "soldiers", CAREFUL),
        "aliens": Bot(setup, "aliens", HUNTER),
    }
    while not battle.ended:
        bots[battle.active].give_order(battle)
    return battle
