"""Squads that the computer commands.

A bot sees only what its side knows: the map, its own units, the enemies in view and where it last
knew of the others. It never uses chance, so the same situation always gets the same order.

The sim engine in Rust has to choose the same. `engine/src/bots.rs` says for each function which of
several equally good choices it takes.

How a bot chooses is no rule, and can change at any time. The numbers below are not in the set of
rules for that reason. See docs/adr/0006-old-saves-keep-working.md.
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
# Below this chance to hit, in percent, no shot is any good.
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

    - `caution` is how much the enemy's best shot at a tile counts, compared with the unit's own
      best shot from there, in percent. With 80, an own shot worth 65 and an enemy's worth 50 make
      65 - 40 = 25. With 100, both would count the same.
    - A squad that `creeps` moves each unit once while no enemy is in view, and then goes on
      overwatch. Otherwise it uses all actions to close in, and so does a sniper who is too far
      behind.
    - `lowest_shot` is the lowest chance to hit that is worth a shot, in percent.
    - `move_gain` is how much better another tile has to be before somebody moves there, counted
      like `worth`.
    """

    caution: int
    creeps: bool
    lowest_shot: int = 25
    move_gain: int = 10


CAREFUL = Temper(caution=80, creeps=True)
HUNTER = Temper(caution=40, creeps=False)


@dataclass(frozen=True, slots=True)
class View:
    """What one side knows, and all that a bot may use.

    The `Unit` of an enemy has more than that, such as its `ammo`. A bot MUST NOT read that. In
    Rust, a bot that tries does not compile. Here only the comparison of both sim engines would
    notice.
    """

    side: Side
    turn: int
    map: BattleMap
    sight: frozenset[Position]
    units: tuple[Unit, ...]
    enemies: tuple[Unit, ...]
    last_known: tuple[Position, ...]
    # Tiles that somebody saw before and nobody sees now, with how many events there were when they
    # went out of view. That number only grows, so it works as a clock.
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
    """Say what a shot is worth: its chance to hit, scaled by how hard the weapon hits.

    A rifle does 3 damage on average, so 65% are worth 65. A sniper rifle does 4, so 65% are worth
    86. The average is half of the lowest and the highest damage together. That half is in the 2
    below, so that nothing is rounded before the end.
    """
    weapon = shooter.weapon
    return odds.chance * (weapon.damage_low + weapon.damage_high) // (2 * TYPICAL_DAMAGE)


class Bot:
    def __init__(self, setup: BattleStarted, side: Side, temper: Temper) -> None:
        self.side: Side = side
        self.temper = temper
        width, height = setup.map.width, setup.map.height
        middle = (width // 2, height // 2)
        corners = ((3, 3), (width - 4, 3), (width - 4, height - 4), (3, height - 4))
        # The enemy most likely starts straight across the map from this side: as far from the
        # opposite edges as the middle of this squad is from its own. The corners are 3 tiles away
        # from both edges.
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
        """Return the next order and why, in words that the recording keeps.

        The first unit that has something useful to do gets the order. When nobody has, the turn
        ends.
        """
        # Whoever tears cover apart goes first, so that the others get better shots. False comes
        # before True, hence the `not`. Sorting keeps the order of the IDs among the rest.
        for unit in sorted(view.units, key=lambda unit: not unit.setup.weapon.tears):
            choice = self._order_for(unit, view) if unit.actions else None
            if choice:
                return choice
        return EndTurn(), "Everyone has acted"

    def _order_for(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        """Go through what a unit could do, from the most urgent to the least. None means nothing.

        1. Get out of a building that is about to collapse.
        2. Reload an empty weapon.
        3. Without an enemy in view, go and look for one.
        4. Throw a grenade, if that beats the best shot.
        5. Move to a better tile, if no action is spent yet.
        6. Shoot, if the chance is good enough.
        7. Late in the battle, close in. Before that, wait on overwatch.
        """
        if unit.position in view.unsafe and (way_out := self._leave(unit, view)):
            return way_out
        # A weapon with a `clip` of 0 never holds anything, and an order to load it is not allowed.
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
        # The best chance. Of equal ones, the enemy with the fewest hp, and then the lowest ID. The
        # minus signs are there because `max` looks for the largest.
        chance, target = max(shots, key=lambda s: (s[0], -s[1].hp, -s[1].id), default=(0, None))
        grenade = self._grenade(unit, view, chance)
        if grenade:
            return grenade
        all_actions = view.map.rules.actions_per_turn
        # A sniper needs all actions to fire, so one who moves cannot. So it stays for a shot worth
        # taking, and also while no enemy in view can shoot at it.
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
        """Take the shortest way out of a building that is about to collapse.

        It goes as far as one action does. `reach` looks as far as all actions that are left would
        go, and if even that is not enough, the unit does something else. Of two tiles outside that
        cost the same, the first by position counts.
        """
        speed = unit.setup.speed
        taken = view.occupied | view.held
        reach = view.map.paths.reach(unit.position, unit.actions * speed, taken)
        outside = [(cost, tile) for tile, (cost, _) in reach.items() if tile not in view.unsafe]
        if not outside:
            return None
        path = _path(reach, min(outside)[1])
        now = tuple(tile for tile in path if reach[tile][0] <= speed)
        # Climbing something can take more than one action has, and then `now` is empty.
        return (Move(unit.id, now), "Getting out before the building collapses") if now else None

    def _wait(self, unit: Unit, why: str) -> tuple[Order, str] | None:
        return (Overwatch(unit.id), why) if unit.can_fire else None

    def _grenade(self, unit: Unit, view: View, chance: int) -> tuple[Order, str] | None:
        """Throw a grenade if that beats a shot with this chance to hit.

        It aims at an enemy, and never where it would hurt a friend or the unit itself. Each enemy
        that it hurts counts one point, and another one if that kills. Of equal targets, the enemy
        with the lowest ID counts, because only a higher value replaces the best one so far.
        """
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
            hurt = hurt_by(view.map, unit.position, at, grenade, friends | enemies)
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
        """Move to the best tile to fight from, if one action gets the unit there.

        Of equal tiles, staying wins, and then the first by position. If the way there leads
        through a door that an enemy may be holding, the unit does not go, not even to the second
        best tile.
        """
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
        """Return what a tile is worth to fight from, and the best chance to hit from there.

        That is the best shot from the tile, minus a share of the worst shot at it. These can be
        two different enemies. The share is rounded down.
        """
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
        """Go toward the enemy, or toward where one may be, from cover to cover.

        The unit does not simply walk the way to its goal. It takes the tile it can get to with one
        action from which the rest of the way is cheapest, and cover on a tile makes up for a small
        detour.
        """
        rules = view.map.rules
        slow = unit.setup.weapon.actions == rules.actions_per_turn
        if slow and self._keeps_up(unit, view):
            return self._wait(unit, "Covering the others from behind")
        if self.temper.creeps and unit.actions < rules.actions_per_turn and not slow:
            return self._wait(unit, "Covering the others")
        goal, why = self._goal(unit, view)
        # This starts at the goal and goes backwards, because every step costs the same both ways.
        # So one search gives what the way costs from every tile, instead of one search for each of
        # them.
        to_goal = view.map.paths.reach(goal)
        reach = view.map.paths.reach(unit.position, unit.setup.speed, view.avoid)

        def score(tile: Position) -> tuple[int, Position]:
            cover, owner = view.map.cover(tile, goal)
            # Whoever hides behind a closed door still has to go through it. If it counted as much
            # as a wall, the bot would wait there forever. A door is `crossable`, and a wall is not.
            lasting = owner is None or not view.map.obstacles[owner].crossable
            high = cover >= rules.high_cover and lasting
            # In movement points, where a step costs 2. The tile comes second, so of equal ones the
            # first by position counts.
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
        """Say whether a friend who is no sniper is near.

        Then a sniper does not have to follow yet.
        """
        return any(
            friend.setup.weapon.actions < view.map.rules.actions_per_turn
            and distance_squared(unit.position, friend.position) <= SNIPER_GAP**2
            for friend in view.units
        )

    def _goal(self, unit: Unit, view: View) -> tuple[Position, str]:
        """Return where to go, and why.

        That is the nearest enemy in view, or else the nearest place where one was last known to
        be. Of two that are equally near, it is the first by position. Without either, the bot
        searches the usual places in their order, and goes to the first that nobody on its side has
        looked at yet.
        """
        if view.enemies:
            nearest = min(
                (enemy.position for enemy in view.enemies),
                key=lambda tile: (distance_squared(unit.position, tile), tile),
            )
            return nearest, "Closing in for a better shot"
        # A shot out of the dark can come into view above something where nobody can stand, such as
        # a truck. Maybe nobody ever sees that tile. So this goes to one beside it, and only for as
        # long as nobody sees that one.
        places = {tile: _open_tile_near(view.map, tile, unit.position) for tile in view.last_known}
        known = [at for tile, at in places.items() if at == tile or at not in view.sight]
        if known:
            nearest = min(
                known,
                key=lambda tile: (distance_squared(unit.position, tile), tile),
            )
            return nearest, "Heading for an enemy's last known position"
        search = [_open_tile_near(view.map, tile, unit.position) for tile in self._search]
        seen = view.sight | view.last_seen.keys()
        goal = next((tile for tile in search if tile not in seen), None)
        if goal is None:
            # Whoever is left hides somewhere else, maybe upstairs. Start with places nobody has
            # looked at, which get a -1, then the ones seen longest ago, and take the closest of
            # them.
            ways = view.map.paths.reach(unit.position)
            unseen = (tile for tile in ways if tile not in view.sight)
            goal = min(
                unseen,
                key=lambda tile: (view.last_seen.get(tile, -1), ways[tile][0], tile),
                default=search[0],
            )
        return goal, "Searching for the enemy"


def _open_tile_near(battle_map: BattleMap, tile: Position, here: Position) -> Position:
    """Return the tile on the ground nearest to a place that somebody can stand on.

    Of two that are equally near, it is the first by position. If there is none, it is `here`.
    """
    if battle_map.standable(tile):
        return tile
    ground = (t for t in battle_map.floors if t.level == 0 and battle_map.standable(t))
    return min(ground, key=lambda other: (distance_squared(tile, other), other), default=here)


def _path(
    reach: dict[Position, tuple[int, Position | None]], end: Position
) -> tuple[Position, ...]:
    """List the steps to a tile, without the one where the path starts.

    `reach` has the tile before each tile, so the path can only be followed from its end.
    """

    def backwards() -> Iterator[Position]:
        tile = end
        while (before := reach[tile][1]) is not None:
            yield tile
            tile = before

    return tuple(reversed(list(backwards())))


def _part_before_held_door(
    unit: Unit, path: tuple[Position, ...], view: View
) -> tuple[Position, ...]:
    """Cut a path off in front of a closed door that has no room to open.

    Something may stand there, or an enemy was last known to. A bot tries such a door once a turn
    and waits for the rest of it. Whoever is behind it can still open it, because the door swings
    toward them.
    """
    here = unit.position
    for index, step in enumerate(path):
        doors = view.map.closed_doors_between(here, step)
        if not all(view.map.can_swing(door, view.last_known) for door in doors):
            return path[:index]
        here = step
    return path


def play(setup: BattleStarted) -> Battle:
    """Let two bots fight a battle to its end."""
    battle = Battle(setup)
    bots = {
        "soldiers": Bot(setup, "soldiers", CAREFUL),
        "aliens": Bot(setup, "aliens", HUNTER),
    }
    while not battle.ended:
        bots[battle.active].give_order(battle)
    return battle
