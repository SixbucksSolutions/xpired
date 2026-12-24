"""Setups that make no sense, and setups with numbers around every limit.

Both sim engines have to refuse the same ones. The limits themselves are in `xpired/checks.py` and
`xpired/rules.py`.
"""

import json
from collections.abc import Iterator
from dataclasses import fields, replace
from itertools import product

from helpers import crate, door, field, ground, ladder, pane, unit, wall, with_tiles
from rust_engine import ENGINE
from xpired import codec
from xpired.checks import FARTHEST_SIGHT, LONGEST_SIDE
from xpired.drawing import GRASS, ROOF, TERRAIN, WATER
from xpired.events import FORMAT, BattleStarted, UnitSetup
from xpired.map_data import (
    ANYTHING,
    HIGH,
    LOW,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    Structure,
    TerrainType,
    Tile,
)
from xpired.rules import (
    GREATEST_HEIGHT,
    HIGHEST_CHANCE,
    HIGHEST_COST,
    HIGHEST_HP,
    LARGEST_NUMBER,
    RULES,
    Rules,
)

_SIZE = 8
_CRATE, _DOOR, _WEST_WALL, _EAST_WALL = 1, 2, 3, 4
_TOP = Position(6, 6, 1)

# Texts that are no seed. The tests in Rust use the same ones.
_BAD_SEEDS: list[str] = json.loads(
    (ENGINE / "tests" / "rules" / "dice.json").read_text(encoding="utf-8")
)["bad_seeds"]

# Mistakes with limits are nearly always off by one, such as `<` instead of `<=`. So these are the
# limits themselves, the numbers right after them, and a few around 0. 1 << 31 is the first number
# that does not fit into an `i32`, and `LARGEST_NUMBER` the last one that fits into a `u32`.
_NUMBERS = (
    *(
        -GREATEST_HEIGHT - 1,
        -GREATEST_HEIGHT,
        -HIGHEST_CHANCE - 1,
        -HIGHEST_CHANCE,
        -1,
        0,
        1,
        2,
        3,
        4,
    ),
    *(FARTHEST_SIGHT, FARTHEST_SIGHT + 1, HIGHEST_CHANCE, HIGHEST_CHANCE + 1),
    *(LONGEST_SIDE, LONGEST_SIDE + 1, GREATEST_HEIGHT, GREATEST_HEIGHT + 1),
    *(HIGHEST_HP, HIGHEST_HP + 1, 1 << 31, LARGEST_NUMBER, LARGEST_NUMBER + 1),
)


def _good() -> BattleStarted:
    """Return a setup with nothing wrong, whose map has a crate, a door, a ladder and a building."""
    supports = (_WEST_WALL, _EAST_WALL)
    data = field(
        crate(_CRATE, 3, 3, LOW),
        door(_DOOR, Edge(4, 1, 0, WEST_EDGE)),
        wall(_WEST_WALL, Edge(6, 6, 0, WEST_EDGE), HIGH),
        wall(_EAST_WALL, Edge(7, 6, 0, WEST_EDGE), HIGH),
        width=_SIZE,
        height=_SIZE,
        roof=(_TOP,),
        links=(ladder(ground(6, 5), _TOP),),
    )
    hut = Structure(
        name="Hut",
        tiles=(ground(6, 6), _TOP),
        obstacles=supports,
        links=(0,),
        supports=supports,
        needs=1,
    )
    return BattleStarted(
        format=FORMAT,
        seed="1",
        max_turns=2,
        rules=RULES,
        map=replace(data, structures=(hut,)),
        units=(unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(5, 1))),
    )


def bad_setups() -> Iterator[tuple[str, BattleStarted]]:
    good = _good()
    soldier, alien = good.units
    yield "an older format", replace(good, format=FORMAT - 1)
    yield "two units with the same ID", replace(good, units=(soldier, replace(alien, id=1)))
    together = replace(alien, position=soldier.position)
    yield "two units on the same tile", replace(good, units=(soldier, together))
    yield "a unit with the ID 0", replace(good, units=(soldier, replace(alien, id=0)))
    outside = replace(alien, position=ground(99, 1))
    yield "a unit outside the map", replace(good, units=(soldier, outside))
    inside = replace(alien, position=ground(3, 3))
    yield "a unit inside an obstacle", replace(good, units=(soldier, inside))
    yield "only soldiers", replace(good, units=(soldier,))
    yield "only aliens", replace(good, units=(alien,))
    yield "nobody", replace(good, units=())
    yield "no turns", replace(good, max_turns=0)
    for text in _BAD_SEEDS:
        yield f"the seed {text!r}", replace(good, seed=text)
    yield "a unit that is dead already", replace(good, units=(soldier, replace(alien, hp=0)))
    weapon = replace(alien.weapon, damage_low=3, damage_high=2)
    yield (
        "more damage at least than at most",
        replace(good, units=(soldier, replace(alien, weapon=weapon))),
    )
    upstairs = replace(alien, position=_TOP)
    crowded = replace(good, map=_flooded(good.map, soldier.position), units=(soldier, upstairs))
    yield "no room below a building", crowded
    for what, data in _bad_maps(good.map):
        yield what, replace(good, map=data)


def _flooded(data: MapData, only: Position) -> MapData:
    """Put all of the ground under water, apart from one tile."""

    def flood(tile: Tile) -> Tile:
        dry = tile.level or tile.position == only
        return tile if dry else tile._replace(terrain=WATER)

    wet = with_tiles(data, flood)
    return replace(wet, terrain=(*wet.terrain, TERRAIN[WATER]))


def _bad_maps(data: MapData) -> Iterator[tuple[str, MapData]]:
    first = data.tiles[0]
    for what, tile in (
        ("a tile that is there twice", first),
        ("a tile outside the map", first._replace(x=data.width)),
        ("a tile of unknown ground", first._replace(level=1, terrain="?")),
        ("a tile that rises by an odd number", first._replace(level=1, terrain=ROOF, rise=3)),
    ):
        yield what, replace(data, tiles=(*data.tiles, tile))
    grass = TERRAIN[GRASS]
    kinds: tuple[tuple[str, TerrainType], ...] = (
        ("two kinds of ground with one letter", grass),
        ("a kind of ground without a letter", replace(grass, letter="")),
        ("a kind of ground with two letters", replace(grass, letter="ab")),
    )
    for what, kind in kinds:
        yield what, replace(data, terrain=(*data.terrain, kind))
    for what, obstacle in _bad_obstacles():
        yield what, replace(data, obstacles=(*data.obstacles, obstacle))
    nowhere = Position(0, 0, 5)
    for what, link in (
        ("a link from nowhere", ladder(nowhere, ground(0, 0))),
        ("a link to nowhere", ladder(ground(0, 0), nowhere)),
    ):
        yield what, replace(data, links=(*data.links, link))
    (hut,) = data.structures
    for what, building in (
        ("a building with a tile that is not there", replace(hut, tiles=(*hut.tiles, nowhere))),
        ("a building with an obstacle that is not there", replace(hut, obstacles=(77,))),
        ("a building with a link that is not there", replace(hut, links=(0, 1))),
        ("a building with a support that is not there", replace(hut, supports=(3, 77))),
        ("a building that a door carries", replace(hut, supports=(_DOOR, 3))),
        ("a building with the same support twice", replace(hut, supports=(3, 3, 4))),
        ("a building that needs more supports than it has", replace(hut, needs=3)),
    ):
        yield what, replace(data, structures=(building,))


def _bad_obstacles() -> Iterator[tuple[str, ObstacleData]]:
    box, way = crate(9, 0, 5, LOW), door(9, Edge(2, 5, 0, NORTH_EDGE))
    glass = pane(9, Edge(2, 5, 0, WEST_EDGE))
    yield "two obstacles with the same ID", replace(box, id=_CRATE)
    yield "an obstacle on an edge and on a tile", replace(box, edge=glass.edge)
    yield "an obstacle that is nowhere", replace(box, tiles=())
    yield "an obstacle on the same tile twice", replace(box, tiles=(*box.tiles, *box.tiles))
    yield "an obstacle on a tile that is not there", replace(box, tiles=(Position(0, 5, 3),))
    yield "an obstacle that breaks before anything hits it", replace(box, hp=0)
    yield "a door on a tile", replace(box, starts_open=False, swings_into=ground(0, 5))
    yield "a door that does not swing", replace(way, swings_into=None)
    yield "a door that swings into a tile further away", replace(way, swings_into=ground(3, 5))
    yield (
        "a door that swings to another level",
        replace(way, swings_into=Position(2, 5, 1)),
    )
    yield (
        "a door that swings out of the map",
        door(9, Edge(_SIZE, 5, 0, WEST_EDGE)),
    )
    yield "a wall that swings", replace(glass, swings_into=ground(2, 5))


type Json = dict[str, Json] | list[Json] | str | int | bool | None
type _Path = tuple[str | int, ...]


def setups_with_odd_numbers() -> Iterator[tuple[str, Json]]:
    """Put odd numbers in the place of others, one at a time. Most of these make no sense.

    Setups are plain JSON here, as a sim engine gets them.
    """
    good: Json = codec.encode(_good())
    for path, number in product(_places_of_numbers(good), _NUMBERS):
        name = ".".join(map(str, path))
        yield f"{number} as {name}", _with_number(good, path, number)


def _places_of_numbers(value: Json) -> Iterator[_Path]:
    """List the ways to all numbers. Of a list of larger things, the first and last are enough.

    A way is what to look up, one after the other: ("units", 0, "hp") is the health of the first
    unit.
    """
    # `isinstance` would take `True` for a number too, because `bool` is a kind of `int`.
    if type(value) is int:
        yield ()
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from ((key, *path) for path in _places_of_numbers(item))
    elif isinstance(value, list):
        is_row = not any(isinstance(item, dict | list) for item in value)
        for index in range(len(value)):
            if not is_row and 0 < index < len(value) - 1:
                continue
            yield from ((index, *path) for path in _places_of_numbers(value[index]))


def _with_number(value: Json, path: _Path, number: int) -> Json:
    if not path:
        return number
    key, *rest = path
    if isinstance(value, dict) and isinstance(key, str):
        return value | {key: _with_number(value[key], tuple(rest), number)}
    if isinstance(value, list) and isinstance(key, int):
        changed = [*value]
        changed[key] = _with_number(value[key], tuple(rest), number)
        return changed
    raise TypeError(f"There is nothing at {key!r}.")


def extreme_setups() -> Iterator[tuple[str, BattleStarted]]:
    """Make battles whose rules and people have the largest or the smallest numbers allowed.

    No sum may get too large for a sim engine when they are played. Python has no largest number,
    and Rust stops at once when one does not fit (docs/speed.md#compiler-options).
    """
    good = _good()
    most = Rules(
        version=LARGEST_NUMBER,
        # With as many as the limit allows, a turn would take very long.
        actions_per_turn=4,
        close_range=HIGHEST_CHANCE,
        height_bonus=HIGHEST_CHANCE,
        bonus_height=GREATEST_HEIGHT,
        reaction_percent=100,
        lowest_chance=100,
        highest_chance=100,
        flank_critical_bonus=HIGHEST_CHANCE,
        critical_damage=HIGHEST_HP,
        low_cover=HIGHEST_CHANCE,
        high_cover=HIGHEST_CHANCE,
        cliff_height=GREATEST_HEIGHT,
        step_cost=HIGHEST_COST,
        diagonal_cost=HIGHEST_COST,
        vault_cost=HIGHEST_COST,
        easy_step=GREATEST_HEIGHT,
        highest_step=GREATEST_HEIGHT,
        eye_height=GREATEST_HEIGHT,
        lean_height=GREATEST_HEIGHT,
        glass_height=GREATEST_HEIGHT,
        throw_height=GREATEST_HEIGHT,
        blast_height=GREATEST_HEIGHT,
        fall_damage=HIGHEST_CHANCE,
        fall_height=1,
        collapse_damage=HIGHEST_HP,
        rubble_height=GREATEST_HEIGHT,
        rubble_hp=HIGHEST_HP,
        rubble_toughness=UNBREAKABLE,
    )
    least = replace(
        Rules(**dict.fromkeys((each.name for each in fields(Rules)), 1)),
        close_range=0,
        height_bonus=0,
        reaction_percent=0,
        lowest_chance=0,
        flank_critical_bonus=0,
        critical_damage=0,
        easy_step=0,
        fall_damage=0,
        collapse_damage=0,
        rubble_toughness=ANYTHING,
    )
    for name, rules in (("the most", most), ("the least", least)):
        for sign in (1, -1):
            # Only with a lot of damage does the battle end soon.
            damage = HIGHEST_HP if sign > 0 else 0
            people = tuple(_extreme(each, sign * HIGHEST_CHANCE, damage) for each in good.units)
            land = with_tiles(good.map, lambda tile, sign=sign: _on_a_cliff(tile, sign))
            what = "highest" if sign > 0 else "lowest"
            yield (
                f"{name} of every rule and the {what} chances",
                replace(good, rules=rules, units=people, map=land),
            )


def _on_a_cliff(tile: Tile, sign: int) -> Tile:
    """Put one half of the land very high, and the other half very low.

    As high as the limit allows, a battle that goes on takes long in Python.
    """
    height = GREATEST_HEIGHT if sign > 0 else GREATEST_HEIGHT // 10
    side = sign if tile.x < _SIZE // 2 else -sign
    return tile._replace(height=side * height, rise=height if tile.x == 2 else 0)


def _extreme(person: UnitSetup, chances: int, damage: int) -> UnitSetup:
    weapon = replace(
        person.weapon,
        aim=chances,
        near=chances,
        far=chances,
        damage_low=damage,
        damage_high=damage,
        critical=chances,
        clip=LARGEST_NUMBER,
        reach=LARGEST_NUMBER,
        cover_damage=HIGHEST_HP,
    )
    grenade = replace(
        person.grenades[0],
        reach=LARGEST_NUMBER,
        blast=LARGEST_NUMBER,
        damage=damage,
        wall_blast=LARGEST_NUMBER,
        wall_damage=HIGHEST_HP,
    )
    return replace(
        person,
        hp=HIGHEST_HP,
        aim=chances,
        sight=FARTHEST_SIGHT,
        speed=LARGEST_NUMBER,
        weapon=weapon,
        grenades=(grenade,) * 2,
    )
