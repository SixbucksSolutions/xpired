"""The rules of a battle. Orders go in, events come out.

docs/rules.md has them in words, and decides who is right. The sim engine in Rust has to come to the
same events.
"""

from collections.abc import Collection, Iterable
from dataclasses import dataclass, replace
from math import isqrt
from typing import assert_never

from xpired.battle_map import BattleMap
from xpired.checks import check_unit
from xpired.dice import Dice, seed_from_text
from xpired.events import (
    FORMAT,
    SIDES,
    UNKNOWN_UNIT,
    BattleEnded,
    BattleStarted,
    BuildingCollapsed,
    BuildingWeakened,
    DoorBlocked,
    DoorUsed,
    EndReason,
    EndTurn,
    EnemySighted,
    Event,
    Grenade,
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
    ShotFired,
    ShotResult,
    Side,
    SightChanged,
    TeamBriefed,
    ThrowGrenade,
    TurnStarted,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UnitRevealed,
    UnitSetup,
    UnitSpotted,
    UseDoor,
    other_side,
)
from xpired.map_data import (
    ANYTHING,
    EXPLOSIONS,
    UNBREAKABLE,
    Position,
    distance_squared,
)
from xpired.rules import LARGEST_NUMBER, Rules, check_rules


class IllegalOrderError(ValueError):
    """The rules do not allow this order right now."""


@dataclass(slots=True)
class Unit:
    setup: UnitSetup
    position: Position
    # Everything from here on changes during a battle, and so does `position`.
    hp: int
    ammo: int
    # A throw uses the first one.
    grenades: tuple[Grenade, ...]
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

    @property
    def can_fire(self) -> bool:
        return self.ammo > 0 and self.actions >= self.setup.weapon.actions


@dataclass(frozen=True, slots=True)
class ShotOdds:
    """The line a shot takes, and what that means for it.

    `start` and `end` differ from where the two units stand when one of them leans out.
    `cover_owner` is the ID of the obstacle that gives the cover. It is None for the ground, and
    when there is no cover.
    """

    start: Position
    end: Position
    chance: int
    cover: int
    cover_owner: int | None
    flanked: bool


def has_shot(battle_map: BattleMap, shooter: UnitSetup, start: Position, target: Position) -> bool:
    """Say whether a unit on one tile could fire at another, if its side sees the target.

    Either the unit sees that far itself, or its weapon reaches that far and a teammate does the
    seeing.
    """
    if target in battle_map.sight.visible_from(start, shooter.sight):
        return True
    in_reach = distance_squared(start, target) <= shooter.weapon.reach**2
    return in_reach and battle_map.sight.can_see(start, target)


def shot_odds(
    battle_map: BattleMap,
    shooter: UnitSetup,
    start: Position,
    target: Position,
    *,
    reaction: bool = False,
) -> ShotOdds:
    """Work out the chance to hit from one tile to another.

    It does not ask whether the shooter sees the target. If no line is open, it takes the one
    between the two tiles. `reaction` means a shot on overwatch.
    """
    lines = battle_map.sight.sight_lines(start, target) or ((start, target),)
    covers = [battle_map.cover(target, line[0]) for line in lines]
    # The shooter takes the line with the least cover. `min` returns the first of several equal
    # ones, and the lines are in the order that the rules ask for.
    best = min(range(len(lines)), key=lambda index: covers[index][0])
    cover, owner = covers[best]
    distance = isqrt(distance_squared(start, target))
    weapon, rules = shooter.weapon, battle_map.rules
    chance = shooter.aim + weapon.aim - cover
    chance += weapon.near * max(0, rules.close_range - distance)
    chance -= weapon.far * max(0, distance - rules.close_range)
    tiles = battle_map.tiles
    if tiles[start].middle - tiles[target].middle >= rules.bonus_height:
        chance += rules.height_bonus
    if reaction:
        chance = chance * rules.reaction_percent // 100
    chance = max(rules.lowest_chance, min(rules.highest_chance, chance))
    # Whoever has only poor cover, such as a wire fence, is flanked too.
    return ShotOdds(*lines[best], chance, cover, owner, flanked=cover < rules.low_cover)


def can_throw(battle_map: BattleMap, start: Position, at: Position) -> bool:
    return battle_map.sight.can_see(start, at) or battle_map.sight.clear_arc(start, at)


def glass_in_the_way(battle_map: BattleMap, start: Position, at: Position) -> tuple[int, ...]:
    """Return the IDs of the glass walls that a grenade breaks on its way.

    It takes the first way without any glass, or the first one of all if every way has some. The
    lines of sight come first, in their own order, and then the arc.
    """
    sight = battle_map.sight
    ways = [sight.shattered_by(*line) for line in sight.sight_lines(start, at)]
    if sight.clear_arc(start, at):
        ways.append(sight.shattered_by(start, at, in_an_arc=True))
    # An empty tuple is False, and False is less than True. So the first empty one is the smallest.
    return min(ways, key=bool)


def critical_chance(rules: Rules, shooter: UnitSetup, odds: ShotOdds) -> int:
    """Return the chance that a hit is critical. A shot on overwatch never is."""
    return shooter.weapon.critical + (rules.flank_critical_bonus if odds.flanked else 0)


def _tiles_in_reach(battle_map: BattleMap, center: Position, limit: int) -> set[Position]:
    """Return the tiles that an explosion could reach if nothing were in the way.

    `limit` is the square of a distance, as in `Grenade`.
    """
    # A blast can be far larger than the map, and then most of these tiles would not exist.
    reach = min(isqrt(limit), max(battle_map.width, battle_map.height))
    tiles = battle_map.tiles
    height, reach_up = tiles[center].middle, battle_map.rules.blast_height
    return {
        tile
        for dy in range(-reach, reach + 1)
        for dx in range(-reach, reach + 1)
        if dx * dx + dy * dy <= limit
        for level in range(battle_map.levels)
        if (tile := Position(center.x + dx, center.y + dy, level)) in tiles
        and abs(tiles[tile].middle - height) < reach_up
    }


def blast_tiles(battle_map: BattleMap, center: Position, limit: int) -> set[Position]:
    """Return the tiles where an explosion hurts people.

    Nobody leans for this, and a ladder does not help.
    """
    return {
        tile
        for tile in _tiles_in_reach(battle_map, center, limit)
        if battle_map.sight.clear_line(center, tile)
    }


def obstacles_in_blast(battle_map: BattleMap, center: Position, grenade: Grenade) -> list[int]:
    """List the IDs of the obstacles that an explosion damages, from the lowest to the highest."""
    tiles = {
        tile
        for tile in _tiles_in_reach(battle_map, center, grenade.wall_blast)
        if tile.level == center.level or battle_map.sight.can_see(center, tile)
    }

    def touches(x: int, y: int, level: int) -> bool:
        return Position(x, y, level) in tiles

    return sorted(
        obstacle.id
        for obstacle in battle_map.obstacles.values()
        if obstacle.toughness <= EXPLOSIONS
        and any(
            # The two tiles beside the edge: the one it is the west or north side of, and the other
            # one.
            touches(edge.x, edge.y, edge.level)
            or touches(edge.x - (edge.axis == 0), edge.y - (edge.axis == 1), edge.level)
            for edge in battle_map.edges_of[obstacle.id]
        )
    )


def hurt_by(
    battle_map: BattleMap, center: Position, grenade: Grenade, people: Collection[Position]
) -> set[Position]:
    """Return which of these people a grenade would hurt, without throwing it.

    A wall that the grenade destroys protects nobody, so the last line looks at a map without those.
    Such a map takes long to make. So the two lines before it settle what they can: with fewer
    obstacles, more people get hurt and never fewer. If everybody near is hurt already, or nothing
    breaks, the answer is known.
    """
    near = _tiles_in_reach(battle_map, center, grenade.blast).intersection(people)
    hurt = near & blast_tiles(battle_map, center, grenade.blast)
    broken = [
        obstacle
        for obstacle in obstacles_in_blast(battle_map, center, grenade)
        if battle_map.obstacle_hp[obstacle] <= grenade.wall_damage
    ]
    if hurt == near or not broken:
        return hurt
    return near & blast_tiles(battle_map.without(broken), center, grenade.blast)


def landing(battle_map: BattleMap, start: Position, taken: frozenset[Position]) -> Position:
    """Return the tile where somebody lands who falls from `start`, whose own floor is gone.

    `below` has the levels that still have a tile right under it. The highest of them is where the
    fall ends. The nearest free tile on that level counts, or else one on a lower level. Of equally
    near ones, it is the first position.
    """
    levels = range(start.level)
    below = [level for level in levels if start._replace(level=level) in battle_map.tiles]
    free = (
        tile
        for tile in battle_map.floors
        if tile.level <= max(below, default=0) and battle_map.standable(tile) and tile not in taken
    )
    return min(free, key=lambda tile: (-tile.level, distance_squared(start, tile), tile))


class Battle:
    def __init__(self, setup: BattleStarted) -> None:
        if setup.format != FORMAT:
            raise ValueError(f"This engine reads format {FORMAT}, not {setup.format}.")
        check_rules(setup.rules)
        self.setup = setup
        self.map = BattleMap(setup.map, setup.rules)
        # By ID, so every loop over the units goes in that order. The rules ask for it, because the
        # order of events and of dice depends on it.
        self.units = {
            unit.id: Unit(unit, unit.position, unit.hp, unit.weapon.clip, unit.grenades)
            for unit in sorted(setup.units, key=lambda unit: unit.id)
        }
        self._check_setup()
        self.turn = 1
        self.active: Side = SIDES[0]
        self.ended: BattleEnded | None = None
        self.events: list[Event] = []
        # What each side learned of these events. A player is sent this and never `events`.
        self.known: dict[Side, list[Event]] = {side: [] for side in SIDES}
        # The tiles that each side sees now, and the IDs of the enemies on them.
        self.sight: dict[Side, frozenset[Position]] = {side: frozenset() for side in SIDES}
        self.spotted: dict[Side, set[int]] = {side: set() for side in SIDES}
        # Where each side last knew of an enemy, also of those that it sees now.
        self.last_known: dict[Side, dict[int, Position]] = {side: {} for side in SIDES}
        # When each side last lost sight of a tile. The number of events so far serves as the clock.
        # Bots search where nobody has looked for the longest time.
        self.last_seen: dict[Side, dict[Position, int]] = {side: {} for side in SIDES}
        # The buildings that are about to collapse, by number, each with the unit that caused it.
        self.collapsing: dict[int, Unit] = {}
        self._dice = Dice(seed_from_text(setup.seed), "battle")
        self._record(setup)
        self._start_turn()
        self._refresh_sight()

    def _check_setup(self) -> None:
        positions = [unit.position for unit in self.units.values()]
        if len(self.units) != len(self.setup.units) or len(set(positions)) != len(positions):
            raise ValueError("Every unit needs its own ID and its own tile.")
        if not 1 <= self.setup.max_turns <= LARGEST_NUMBER:
            raise ValueError(f"A battle cannot last {self.setup.max_turns} turns.")
        for unit in self.units.values():
            check_unit(unit.setup)
            if not self.map.standable(unit.position):
                raise ValueError(f"{unit.setup.name} cannot stand at {tuple(unit.position)}.")
        if {unit.side for unit in self.units.values()} != set(SIDES):
            raise ValueError("Both sides need at least one unit.")
        # `landing` needs a free tile for everybody. The ground never loses any room, so it is
        # enough to count once, here.
        room = sum(tile.level == 0 and self.map.standable(tile) for tile in self.map.floors)
        if self.map.structures and room < len(self.units):
            raise ValueError("The ground needs room for everybody, in case a building falls.")

    def living(self, side: Side) -> list[Unit]:
        return [unit for unit in self.units.values() if unit.side == side and unit.alive]

    def unit_at(self, tile: Position) -> Unit | None:
        return next((u for u in self.units.values() if u.alive and u.position == tile), None)

    def can_target(self, unit: Unit, target: Unit) -> bool:
        return target.id in self.spotted[unit.side] and has_shot(
            self.map, unit.setup, unit.position, target.position
        )

    def occupied(self, side: Side) -> frozenset[Position]:
        """Return the tiles where a side sees somebody. There may be others that it does not see."""
        tiles = {unit.position for unit in self.living(side)}
        return frozenset(tiles | {self.units[enemy].position for enemy in self.spotted[side]})

    def can_use_door(self, unit: Unit, door: int) -> bool:
        """Say whether a unit's side sees nothing in the way of a door. Somebody unseen may be."""
        return self.map.can_swing(door, self.occupied(unit.side) - {unit.position})

    def unsafe(self) -> frozenset[Position]:
        """Return the tiles of every building that is about to collapse. Both sides know them."""
        buildings = (self.map.structures[number] for number in self.collapsing)
        return frozenset(tile for building in buildings for tile in building.tiles)

    def submit(self, order: Order, why: str = "") -> list[Event]:
        self.check(order)
        start = len(self.events)
        self._record(OrderGiven(self.active, order, why))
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
                self._record(OverwatchSet(unit.id))
            case Reload():
                unit = self.units[order.unit]
                unit.actions -= 1
                unit.ammo = unit.setup.weapon.clip
                self._record(Reloaded(unit.id))
            case UseDoor():
                unit = self.units[order.unit]
                unit.actions -= 1
                self._use_door(unit, order.door)
            case EndTurn():
                self._end_turn()
        return self.events[start:]

    def check(self, order: Order) -> None:
        if self.ended:
            raise IllegalOrderError("The battle is over.")
        self._check(order)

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
                self._check_ready(unit)
            case Reload():
                self._check_reload(unit)
            case UseDoor():
                self._check_door(unit, order.door)

    def _check_ready(self, unit: Unit) -> None:
        needed = unit.setup.weapon.actions
        if unit.actions < needed:
            raise IllegalOrderError(f"{unit.setup.name} needs {needed} actions to fire.")
        if unit.ammo < 1:
            raise IllegalOrderError(f"{unit.setup.name} is out of ammunition.")

    def _check_reload(self, unit: Unit) -> None:
        if unit.ammo == unit.setup.weapon.clip:
            raise IllegalOrderError(f"{unit.setup.name} is already loaded.")

    def _check_door(self, unit: Unit, door: int) -> None:
        if door not in self.map.doors_beside(unit.position):
            raise IllegalOrderError(f"{unit.setup.name} is not beside a door with the ID {door}.")
        if not self.can_use_door(unit, door):
            kind = self.map.obstacles[door].kind
            raise IllegalOrderError(f"The {kind} cannot move, because something is in its way.")

    def _check_shot(self, unit: Unit, target_id: int) -> None:
        # Somebody unseen, somebody dead and an ID that nobody has all get the same answer. It comes
        # before the one about the weapon, so that they get it with an empty weapon too.
        if target_id not in self.spotted[unit.side]:
            raise IllegalOrderError("The target is not an enemy in view.")
        target = self.units[target_id]
        self._check_ready(unit)
        if not self.can_target(unit, target):
            raise IllegalOrderError(f"{unit.setup.name} has no shot at {target.setup.name}.")

    def _check_throw(self, unit: Unit, at: Position) -> None:
        if not unit.grenades:
            raise IllegalOrderError(f"{unit.setup.name} has no grenades.")
        if distance_squared(unit.position, at) > unit.grenades[0].reach ** 2:
            raise IllegalOrderError("That tile is too far to throw to.")
        if at not in self.sight[unit.side]:
            raise IllegalOrderError("Nobody on this team can see that tile.")
        # Everybody knows the whole map, so this reason tells nobody anything new.
        if not can_throw(self.map, unit.position, at):
            raise IllegalOrderError("Something solid is in the way of a throw to that tile.")

    def _check_path(self, unit: Unit, path: tuple[Position, ...]) -> None:
        if not path:
            raise IllegalOrderError("A move needs at least one step.")
        total = 0
        tile = unit.position
        # Only what this side knows counts here. Refusing the order because of somebody unseen would
        # give them away, so `_move` stops in front of them instead.
        occupied = self.occupied(unit.side)
        for step in path:
            cost = self.map.paths.step_cost(tile, step)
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

    def _move(self, unit: Unit, path: tuple[Position, ...]) -> None:
        """Walk a path step by step. If something stops the unit, its action is gone anyway."""
        unit.actions -= 1
        for step in path:
            doors = self.map.closed_doors_between(unit.position, step)
            if not all(self._use_door(unit, door) for door in doors):
                return
            if doors and not self._survives_overwatch(unit):
                return
            # Somebody whom this side did not see. Nothing is recorded for that.
            if self.unit_at(step):
                return
            unit.position = step
            enemy = other_side(unit.side)
            # Whoever watches this step knows where it leads, even if that is out of sight. This has
            # to come before `_refresh_sight`, which may take the unit off the list.
            if unit.id in self.spotted[enemy]:
                self.last_known[enemy][unit.id] = step
            self._record(UnitMoved(unit.id, step))
            self._refresh_sight()
            if not self._survives_overwatch(unit):
                return

    def _survives_overwatch(self, unit: Unit) -> bool:
        """Let every enemy on overwatch who has a shot at a unit fire, until the unit is dead.

        Return whether the unit is still alive and the battle goes on.
        """
        for watcher in self.living(other_side(unit.side)):
            if watcher.overwatch and self.can_target(watcher, unit):
                watcher.overwatch = False
                self._fire(watcher, unit, reaction=True)
                if self.ended or not unit.alive:
                    return False
        return True

    def _use_door(self, unit: Unit, door: int) -> bool:
        """Open or close a door, and return whether it could move.

        Somebody unseen can be in the way. Then the two have met, and each side learns where the
        other is.
        """
        others = [u for u in self.units.values() if u.alive and u is not unit]
        if self.map.can_swing(door, [other.position for other in others]):
            self._record(DoorUsed(unit.id, door, self.map.use_door(door)))
            self._refresh_sight()
            return True
        self._record(DoorBlocked(unit.id, door))
        space = self.map.obstacles[door].swings_into
        for other in others:
            if other.position == space:
                self._reveal(unit)
                self._reveal(other)
        return False

    def _fire(self, unit: Unit, target: Unit, *, reaction: bool = False) -> None:
        """Fire a shot, whether it was ordered or comes from overwatch.

        The dice are rolled in this order, and both sim engines have to do the same:

        1. Does it hit?
        2. Only after a hit that is not on overwatch: is it critical? It rolls even if the chance is
           0.
        3. Only after a hit: how much damage?
        """
        unit.ammo -= 1
        weapon = unit.setup.weapon
        odds = shot_odds(self.map, unit.setup, unit.position, target.position, reaction=reaction)
        roll = self._dice.roll(1, 100)
        result: ShotResult = "miss"
        if roll <= odds.chance:
            critical = critical_chance(self.setup.rules, unit.setup, odds)
            lands_critical = not reaction and self._dice.roll(1, 100) <= critical
            result = "critical" if lands_critical else "hit"
        # A miss, but it would have been a hit without the cover. So the cover stopped it.
        elif roll <= odds.chance + odds.cover:
            result = "cover"
        self._record(
            ShotFired(
                unit=unit.id,
                target=target.id,
                start=odds.start,
                end=odds.end,
                reaction=reaction,
                chance=odds.chance,
                cover=odds.cover,
                flanked=odds.flanked,
                roll=roll,
                result=result,
            )
        )
        self._reveal(unit)
        self._shatter(self.map.sight.shattered_by(odds.start, odds.end), unit)
        if odds.cover_owner is not None and (result == "cover" or weapon.tears):
            self._damage_obstacles([odds.cover_owner], weapon.cover_damage, ANYTHING, unit)
        if result in ("cover", "miss"):
            return
        damage = self._dice.roll(weapon.damage_low, weapon.damage_high)
        if result == "critical":
            damage += self.setup.rules.critical_damage
        self._hurt(target, damage, unit)
        self._after_losses()

    def _shatter(self, obstacles: tuple[int, ...], by: Unit) -> None:
        """Break all glass that a shot or a grenade went through, whatever its hp or toughness.

        They are damaged together, so each one takes what the strongest needs.
        """
        enough = max((self.map.obstacle_hp[obstacle] for obstacle in obstacles), default=0)
        self._damage_obstacles(obstacles, enough, UNBREAKABLE, by)

    def _reveal(self, unit: Unit) -> None:
        """Tell the other side where a unit is, unless it sees the unit anyway."""
        enemy = other_side(unit.side)
        if unit.id not in self.spotted[enemy]:
            self.last_known[enemy][unit.id] = unit.position
            self._record(UnitRevealed(enemy, unit.id, unit.position))

    def _throw(self, unit: Unit, at: Position) -> None:
        unit.actions = 0
        grenade, unit.grenades = unit.grenades[0], unit.grenades[1:]
        self._shatter(glass_in_the_way(self.map, unit.position, at), unit)
        # Break things before looking who is hurt, because only what still stands protects anybody.
        # The damage is recorded after the explosion, so `_damage` and `_report` are two functions.
        obstacles = obstacles_in_blast(self.map, at, grenade)
        damage = self._damage(obstacles, grenade.wall_damage, EXPLOSIONS)
        blast = blast_tiles(self.map, at, grenade.blast) & self.map.floors
        self._record(GrenadeExploded(unit.id, at, tuple(sorted(blast))))
        self._report(damage, unit)
        for victim in [u for u in self.units.values() if u.alive and u.position in blast]:
            self._hurt(victim, grenade.damage, unit)
        self._after_losses()

    def _damage_obstacles(
        self, obstacles: Iterable[int], amount: int, breaks: int, by: Unit
    ) -> None:
        self._report(self._damage(obstacles, amount, breaks), by)

    def _damage(self, obstacles: Iterable[int], amount: int, breaks: int) -> list[ObstacleDamaged]:
        """Damage obstacles, and return the events without recording them.

        `breaks` is the toughness that this attack can still damage, such as `ANYTHING` or
        `EXPLOSIONS`. An obstacle can be gone already: when somebody hides behind glass, the shot
        shatters it on its way, before it could damage it as cover.
        """
        return [
            ObstacleDamaged(obstacle, amount, self.map.damage(obstacle, amount))
            for obstacle in obstacles
            if obstacle in self.map.obstacles and self.map.obstacles[obstacle].toughness <= breaks
        ]

    def _report(self, damage: Iterable[ObstacleDamaged], by: Unit) -> None:
        destroyed = False
        for each in damage:
            destroyed = destroyed or each.hp == 0
            self._record(each)
        if destroyed:
            self._refresh_sight()
            self._warn_of_collapse(by)

    def _warn_of_collapse(self, by: Unit) -> None:
        """Tell both sides about every building that has lost too many of its supports."""
        for number in self.map.weakened():
            if number not in self.collapsing:
                self.collapsing[number] = by
                self._record(BuildingWeakened(number, other_side(by.side)))

    def _collapse_buildings(self) -> None:
        """Bring down what the other side broke, now that the active side had a turn to get out."""
        falling = [n for n, by in sorted(self.collapsing.items()) if by.side != self.active]
        for number in falling:
            self._collapse(number, self.collapsing.pop(number))
        if falling:
            self._after_losses()

    def _collapse(self, number: int, by: Unit) -> None:
        """Bring down one building, with everybody in it.

        `inside`, `buried` and `falling` are worked out first, because the upper floors are gone
        afterwards. Buried is whoever has another floor or the roof above them. Falling is whoever
        is upstairs, together with how high they were. Somebody can be both.
        """
        tiles = self.map.structures[number].tiles
        inside = [unit for unit in self.units.values() if unit.alive and unit.position in tiles]
        buried = [
            unit
            for unit in inside
            if any(
                tile[:2] == unit.position[:2] and tile.level > unit.position.level for tile in tiles
            )
        ]
        falling = [
            (unit, self.map.tiles[unit.position].middle) for unit in inside if unit.position.level
        ]
        self._record(BuildingCollapsed(number, self.map.collapse(number)))
        # Both sides know that whoever they last saw up there is not up there any more. They expect
        # them where somebody would land who is alone.
        for known in self.last_known.values():
            for enemy, tile in known.items():
                if tile not in self.map.tiles:
                    known[enemy] = landing(self.map, tile, frozenset())
        self._fall(falling, by)
        for unit in buried:
            if unit.alive:
                self._hurt(unit, self.setup.rules.collapse_damage, by)

    def _fall(self, falling: list[tuple[Unit, int]], by: Unit) -> None:
        """Drop units to the surface below. Each comes with the height it was at.

        They all land before anybody looks around, because their old tiles are gone and nobody can
        see from there. The damage comes in a second loop, after everybody has looked.
        """
        rules = self.setup.rules
        taken = {unit.position for unit in self.units.values() if unit.alive}
        for unit, _ in falling:
            unit.position = landing(self.map, unit.position, frozenset(taken))
            taken.add(unit.position)
        self._refresh_sight()
        for unit, height in falling:
            self._record(UnitMoved(unit.id, unit.position))
            drop = height - self.map.tiles[unit.position].middle
            damage = rules.fall_damage * drop // rules.fall_height
            if damage > 0:
                self._hurt(unit, damage, by)

    def _hurt(self, unit: Unit, amount: int, by: Unit) -> None:
        unit.hp = max(0, unit.hp - amount)
        self._record(UnitDamaged(unit.id, amount, unit.hp))
        if not unit.alive:
            unit.actions = 0
            unit.overwatch = False
            # This comes before the lists below change, so that whoever sees the unit learns that it
            # died.
            self._record(UnitKilled(unit.id, by.id))
            for side in SIDES:
                self.spotted[side].discard(unit.id)
                self.last_known[side].pop(unit.id, None)

    def _after_losses(self) -> None:
        """End the battle if a side has nobody left. Otherwise look around again."""
        left: list[Side] = [side for side in SIDES if self.living(side)]
        if len(left) < len(SIDES):
            self._end(left[0] if left else None, "eliminated")
        else:
            self._refresh_sight()

    def _start_turn(self) -> None:
        self._record(TurnStarted(self.turn, self.active))
        for unit in self.living(self.active):
            unit.actions = self.setup.rules.actions_per_turn
            unit.overwatch = False

    def _end_turn(self) -> None:
        for unit in self.living(self.active):
            unit.actions = 0
        self._collapse_buildings()
        if self.ended:
            return
        if self.active == SIDES[-1]:
            if self.turn == self.setup.max_turns:
                self._end(None, "turn_limit")
                return
            self.turn += 1
        self.active = other_side(self.active)
        self._start_turn()

    def _end(self, winner: Side | None, reason: EndReason) -> None:
        self.ended = BattleEnded(winner, reason, self.turn)
        self._record(self.ended)

    def _refresh_sight(self) -> None:
        """Work out again what each side sees, and record what changed."""
        for side in SIDES:
            views = [
                self.map.sight.visible_from(unit.position, unit.setup.sight)
                for unit in self.living(side)
            ]
            now = frozenset[Position]().union(*views)
            before = self.sight[side]
            if now != before:
                self.sight[side] = now
                self.last_seen[side].update(dict.fromkeys(before - now, len(self.events)))
                self._record(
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
                    self._record(UnitSpotted(side, enemy.id))
            else:
                if enemy.id in spotted:
                    spotted.remove(enemy.id)
                    self._record(UnitLost(side, enemy.id))
                # The side sees the tile where it last knew of this enemy, and the enemy is not
                # there.
                if known.get(enemy.id) in self.sight[side]:
                    del known[enemy.id]

    def _record(self, event: Event) -> None:
        """Add an event, and what each side learns of it.

        That is decided right now, because it depends on whom each side sees at this moment.
        """
        self.events.append(event)
        for side in SIDES:
            known = self._as_known_to(side, event)
            if known:
                self.known[side].append(known)

    def _as_known_to(self, side: Side, event: Event) -> Event | None:
        """Return what a side learns when something happens, or None if it does not notice.

        This names every kind of event. If somebody adds one, `assert_never` makes pyright complain
        until they have decided here what each side learns of it.
        """
        match event:
            # Both sides learn all of it.
            case (
                TurnStarted()
                | ObstacleDamaged()
                | BuildingWeakened()
                | BuildingCollapsed()
                | BattleEnded()
            ):
                return event
            # This is the business of one side.
            case OrderGiven() | SightChanged() | UnitLost():
                return event if event.side == side else None
            # `_reveal` records this only when the side does not see the unit.
            case UnitRevealed():
                return replace(event, unit=UNKNOWN_UNIT) if event.side == side else None
            # Only whoever sees the unit notices.
            case UnitMoved() | UnitDamaged() | OverwatchSet() | Reloaded():
                return event if self._knows(side, event.unit) else None
            case UnitKilled():
                learned = replace(event, by=self._name(side, event.by))
                return learned if self._knows(side, event.unit) else None
            # Both sides notice, and only whoever sees the unit learns who did it.
            case ShotFired() | GrenadeExploded() | DoorUsed() | DoorBlocked():
                return replace(event, unit=self._name(side, event.unit))
            # A side learns something else in the place of these two.
            case BattleStarted():
                return _briefing(side, event)
            case UnitSpotted():
                return self._sighting(side, self.units[event.unit]) if event.side == side else None
            case TeamBriefed() | EnemySighted():
                raise AssertionError("Something was recorded that only a side is told.")
            case _:
                assert_never(event)

    def _sighting(self, side: Side, enemy: Unit) -> EnemySighted:
        setup = replace(enemy.setup, position=enemy.position)
        return EnemySighted(side, setup, enemy.hp, enemy.overwatch)

    def _name(self, side: Side, unit: int) -> int:
        """Return the ID of a unit, or `UNKNOWN_UNIT` if a side does not see who it is."""
        return unit if self._knows(side, unit) else UNKNOWN_UNIT

    def _knows(self, side: Side, unit: int) -> bool:
        return self.units[unit].side == side or unit in self.spotted[side]

    def _numbers(self, tiles: frozenset[Position]) -> tuple[int, ...]:
        """Return the numbers of tiles, as in `SightChanged`, from the lowest to the highest."""
        width, height = self.map.width, self.map.height
        return tuple(sorted(x + width * (y + height * level) for x, y, level in tiles))


def _briefing(side: Side, setup: BattleStarted) -> TeamBriefed:
    return TeamBriefed(
        format=setup.format,
        side=side,
        max_turns=setup.max_turns,
        rules=setup.rules,
        map=setup.map,
        units=tuple(unit for unit in setup.units if unit.side == side),
    )


def replay(events: list[Event]) -> Battle:
    """Play a recorded battle again, from its setup and its orders. All other events follow."""
    if not events or not isinstance(events[0], BattleStarted):
        raise ValueError("A recording starts with a battle_started event.")
    battle = Battle(events[0])
    for event in events:
        if isinstance(event, OrderGiven):
            battle.submit(event.order, event.why)
    return battle


def first_difference(recorded: list[Event], replayed: list[Event]) -> int | None:
    """Return the index of the first event that differs or that only one list has, or None."""
    for index, (old, new) in enumerate(zip(recorded, replayed, strict=False)):
        if old != new:
            return index
    return None if len(recorded) == len(replayed) else min(len(recorded), len(replayed))
