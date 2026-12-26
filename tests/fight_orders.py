"""Orders for battles that compare the sim engines: random ones, and ones that are refused."""

from collections.abc import Sequence

from fight_counts import ORDERS
from xpired.battle import Battle, Unit
from xpired.choices import UnitChoices
from xpired.dice import Dice
from xpired.events import (
    UNKNOWN_UNIT,
    EndTurn,
    Move,
    Order,
    Overwatch,
    Reload,
    Shoot,
    ThrowGrenade,
    UseDoor,
    other_side,
)
from xpired.map_data import DIRECTIONS, Position, distance_squared

# How often each kind of order is chosen when it is possible. Shots, throws and doors are rare
# compared with everywhere a unit can go, so they get more than their share.
_WEIGHTS: dict[type[Order], int] = {
    Move: 8,
    Shoot: 6,
    ThrowGrenade: 5,
    UseDoor: 4,
    Overwatch: 2,
    Reload: 1,
}

# What a recording says about why an order was given. It has to come back unchanged.
_REASONS = (
    "",
    "At random",
    'She said "go"',
    "Žaibas ⚡ — käy!",
    "C:\\battle\t/ </script>",
    "\x01\x7f\u2028",
)

_LONGEST_WALK = 9


def chance(dice: Dice, percent: int) -> bool:
    """Say yes this many times out of 100.

    Everything random in these comparisons comes from our own `Dice`. So every run gives the same
    orders, and anybody can repeat a failure.
    """
    return dice.roll(1, 100) <= percent


def pick[T](dice: Dice, things: Sequence[T]) -> T:
    return things[dice.roll(0, len(things) - 1)]


def shuffled[T](dice: Dice, things: Sequence[T]) -> list[T]:
    left = list(things)
    return [left.pop(dice.roll(0, len(left) - 1)) for _ in things]


def random_reason(dice: Dice) -> str:
    return pick(dice, _REASONS)


def random_order(dice: Dice, battle: Battle, choices: Sequence[UnitChoices]) -> Order:
    ready = [each for each in choices if each.actions and _kinds(each)]
    if not ready or chance(dice, 4):
        return EndTurn()
    unit = pick(dice, ready)
    kinds = [kind for kind in _kinds(unit) for _ in range(_WEIGHTS[kind])]
    kind = pick(dice, kinds)
    if kind is Move:
        return Move(unit.unit, _random_path(dice, battle, unit))
    if kind is Shoot:
        return Shoot(unit.unit, pick(dice, unit.shots).target)
    if kind is ThrowGrenade:
        return ThrowGrenade(unit.unit, _random_target(dice, battle, unit))
    if kind is UseDoor:
        return UseDoor(unit.unit, pick(dice, unit.doors))
    return Overwatch(unit.unit) if kind is Overwatch else Reload(unit.unit)


def _kinds(choices: UnitChoices) -> list[type[Order]]:
    possible: dict[type[Order], bool] = {
        Move: bool(choices.steps),
        Shoot: bool(choices.shots),
        ThrowGrenade: bool(choices.throws),
        UseDoor: bool(choices.doors),
        Overwatch: choices.overwatch,
        Reload: choices.reload,
    }
    return [kind for kind, is_possible in possible.items() if is_possible]


def path_to(choices: UnitChoices, tile: Position) -> tuple[Position, ...]:
    """Return the way to a tile. Each step names only the one before it, so this goes backwards."""
    before = {step.to: step.before for step in choices.steps}
    path: list[Position] = []
    while tile in before:
        path.append(tile)
        tile = before[tile]
    return tuple(reversed(path))


def _random_path(dice: Dice, battle: Battle, choices: UnitChoices) -> tuple[Position, ...]:
    """Move toward an enemy 4 times out of 10, and otherwise to a door, up, or just anywhere."""
    unit = battle.units[choices.unit]
    tiles = [step.to for step in choices.steps]
    aim = dice.roll(1, 10)
    if aim == 1 and (walk := _random_walk(dice, battle, unit)):
        return walk
    goals: list[Position] = []
    if aim in (2, 3, 4, 5):
        # This includes enemies nobody has seen, who may stand in the way.
        goals = [enemy.position for enemy in battle.living(other_side(unit.side))]
    elif aim == 6:
        doors = battle.map.obstacles.values()
        goals = [door.swings_into for door in doors if door.swings_into]
    elif aim == 7:
        goals = [tile for tile in tiles if tile.level > 0]
    if not goals:
        return path_to(choices, pick(dice, tiles))
    goal = pick(dice, goals)
    return path_to(choices, min(tiles, key=lambda tile: (distance_squared(tile, goal), tile)))


def _random_walk(dice: Dice, battle: Battle, unit: Unit) -> tuple[Position, ...]:
    """Go from tile to tile without any goal, for up to 9 steps, as far as the speed allows."""
    occupied = battle.occupied(unit.side)
    path: list[Position] = []
    here, left = unit.position, unit.setup.speed
    for _ in range(dice.roll(1, _LONGEST_WALK)):
        ways = battle.map.paths.neighbors(here)
        steps = [(tile, cost) for tile, cost in ways if cost <= left and tile not in occupied]
        if not steps:
            break
        here, cost = pick(dice, steps)
        left -= cost
        path.append(here)
    return tuple(path)


def _random_target(dice: Dice, battle: Battle, choices: UnitChoices) -> Position:
    """Aim at people or at what carries a building most of the time, as well as that is possible."""
    aim = dice.roll(1, 10)
    unit = battle.units[choices.unit]
    goals: list[Position] = []
    if aim <= 3:
        goals = [enemy.position for enemy in battle.living(other_side(unit.side))]
    elif aim == 4:
        goals = [each.position for each in battle.units.values() if each.alive]
    elif aim <= 7:
        grid = battle.map
        supports = (each for building in grid.structures.values() for each in building.supports)
        edges = (
            edge for each in supports if each in grid.obstacles for edge in grid.edges_of[each]
        )
        goals = [Position(edge.x, edge.y, edge.level) for edge in edges]
    if not goals:
        return pick(dice, choices.throws)
    goal = pick(dice, goals)
    near = [(distance_squared(tile, goal), abs(tile.level - goal.level)) for tile in choices.throws]
    return min(zip(near, choices.throws, strict=True))[1]


def strange_order(dice: Dice, battle: Battle) -> Order:
    """Make up an order without asking whether it is allowed, though often it nearly is."""
    ids = [*battle.units, UNKNOWN_UNIT, max(battle.units) + 1]
    able = [unit.id for unit in battle.living(battle.active)]
    unit_id = pick(dice, able if able and chance(dice, 85) else ids)
    unit = battle.units.get(unit_id)
    kind = pick(dice, tuple(ORDERS))
    if kind is Move:
        return Move(unit_id, _strange_path(dice, battle, unit))
    if kind is Shoot:
        return Shoot(unit_id, pick(dice, ids))
    if kind is ThrowGrenade:
        return ThrowGrenade(unit_id, _any_tile(dice, battle))
    if kind is UseDoor:
        beside = battle.map.doors_beside(unit.position) if unit else ()
        if beside and chance(dice, 60):
            return UseDoor(unit_id, pick(dice, beside))
        obstacles = list(battle.map.obstacle_hp)
        return UseDoor(unit_id, pick(dice, [*obstacles, max(obstacles, default=0) + 1]))
    return Overwatch(unit_id) if kind is Overwatch else Reload(unit_id)


def _any_tile(dice: Dice, battle: Battle) -> Position:
    """Return a tile, or sometimes a place just outside the map or in the air."""
    if chance(dice, 80):
        return pick(dice, battle.setup.map.tiles).position
    grid = battle.map
    x, y = dice.roll(-2, grid.width + 1), dice.roll(-2, grid.height + 1)
    return Position(x, y, dice.roll(0, grid.levels))


def _strange_path(dice: Dice, battle: Battle, unit: Unit | None) -> tuple[Position, ...]:
    way = dice.roll(1, 8)
    if unit is None or way == 1:
        return ()
    here = unit.position
    # Somebody who died upstairs stays where a floor was, even after the building fell.
    if way == 2 or here not in battle.map.tiles:
        return (_any_tile(dice, battle),)
    if way == 3:
        dx, dy = pick(dice, DIRECTIONS)
        return (here._replace(x=here.x + dx, y=here.y + dy),)
    # Somebody can stand in the way of this one, and it can be too long or end with a jump.
    path: list[Position] = []
    for _ in range(dice.roll(1, 2 * _LONGEST_WALK)):
        ways = battle.map.paths.neighbors(here)
        if not ways:
            break
        here = pick(dice, ways)[0]
        path.append(here)
    return (*path, _any_tile(dice, battle)) if way == 4 else tuple(path)
