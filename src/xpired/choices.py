"""What a unit can do next, and what a grenade would do, as far as its side knows.

`engine/src/choices.rs` is the same in Rust, and the comparisons of the two sim engines ask both.
They also take their random orders from here.
"""

from dataclasses import dataclass

from xpired.battle import (
    Battle,
    Unit,
    broken_by,
    can_throw,
    critical_chance,
    hurt_by,
    shot_odds,
)
from xpired.events import Grenade, ThrowGrenade
from xpired.map_data import DIRECTIONS, Position, distance_squared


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
