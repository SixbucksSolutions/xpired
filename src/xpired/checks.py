"""What a map and its people have to be like before a battle can start with them.

`check_rules` in `xpired/rules.py` does the same for the rules. Both sim engines refuse the same
setups, with the same limits for numbers. Those are far beyond any battle we want.
"""

from collections.abc import Iterator
from itertools import chain

from xpired.events import UNKNOWN_UNIT, UnitSetup
from xpired.map_data import (
    DIRECTIONS,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    MapData,
    ObstacleData,
    Position,
)
from xpired.rules import (
    GREATEST_HEIGHT,
    HIGHEST_CHANCE,
    HIGHEST_COST,
    HIGHEST_HP,
    LARGEST_NUMBER,
)

MOST_TILES = 1_000_000
LONGEST_SIDE = 2_000
HIGHEST_LEVEL = 1_000
FARTHEST_SIGHT = 100


def check_map(data: MapData) -> None:
    """Raise a ValueError if a map contradicts itself or is far larger than any we want."""
    problems = chain(
        _problems_of_land(data),
        _problems_of_tiles(data),
        _problems_of_obstacles(data),
        _problems_of_links(data),
        _problems_of_buildings(data),
    )
    for problem in problems:
        raise ValueError(problem)


def _problems_of_land(data: MapData) -> Iterator[str]:
    if not (0 <= data.width <= LONGEST_SIDE and 0 <= data.height <= LONGEST_SIDE):
        yield f"A map cannot be {data.width} by {data.height} tiles."
    if len(data.tiles) > MOST_TILES:
        yield f"A map cannot have {len(data.tiles)} tiles."
    letters: set[str] = set()
    for terrain in data.terrain:
        letter = terrain.letter
        if len(letter) != 1:
            yield f"The terrain {letter!r} needs a name with one letter."
        if letter in letters:
            yield f"The map has two kinds of terrain called {letter!r}."
        letters.add(letter)
        if not 0 <= terrain.cost <= HIGHEST_COST:
            yield f"The terrain {letter!r} cannot cost {terrain.cost}."


def _problems_of_tiles(data: MapData) -> Iterator[str]:
    letters = {terrain.letter for terrain in data.terrain}
    known: set[Position] = set()
    for tile in data.tiles:
        x, y, level = at = tile.position
        if at in known:
            yield f"The map has two tiles at {tuple(at)}."
        known.add(at)
        if not (0 <= x < data.width and 0 <= y < data.height and 0 <= level <= HIGHEST_LEVEL):
            yield f"The tile at {tuple(at)} is outside the map."
        if tile.terrain not in letters:
            yield f"The tile at {tuple(at)} has the unknown terrain {tile.terrain!r}."
        if abs(tile.height) > GREATEST_HEIGHT:
            yield f"The tile at {tuple(at)} cannot be {tile.height} high."
        fits = 0 <= tile.rise <= GREATEST_HEIGHT and tile.rise % 2 == 0
        if not (fits and 0 <= tile.up < len(DIRECTIONS)):
            yield f"The tile at {tuple(at)} cannot rise by {tile.rise} toward direction {tile.up}."


def _problems_of_obstacles(data: MapData) -> Iterator[str]:
    tiles = {tile.position for tile in data.tiles}
    known: set[int] = set()
    for obstacle in data.obstacles:
        name = f"Obstacle {obstacle.id}"
        if obstacle.id in known:
            yield f"The map has two obstacles with the ID {obstacle.id}."
        known.add(obstacle.id)
        least_hp = 0 if obstacle.toughness == UNBREAKABLE else 1
        for what, value, least, most in (
            ("ID", obstacle.id, 0, LARGEST_NUMBER),
            ("height", obstacle.height, 0, GREATEST_HEIGHT),
            ("cover", obstacle.cover, 0, HIGHEST_CHANCE),
            ("toughness", obstacle.toughness, 0, UNBREAKABLE),
            ("hp", obstacle.hp, least_hp, HIGHEST_HP),
        ):
            if not least <= value <= most:
                yield f"{name} cannot have {value} as its {what}."
        if (obstacle.edge is None) != bool(obstacle.tiles):
            yield f"{name} has to be either on an edge or on tiles."
        if len(set(obstacle.tiles)) != len(obstacle.tiles):
            yield f"{name} is on the same tile twice."
        if not tiles.issuperset(obstacle.tiles) or not _is_edge_on_map(obstacle, data):
            yield f"{name} is in a place that is not on the map."
        if not _swings_well(obstacle, tiles):
            yield f"{name} has to swing into a tile beside its edge if it is a door, and only then."


def _is_edge_on_map(obstacle: ObstacleData, data: MapData) -> bool:
    if obstacle.edge is None:
        return True
    x, y, level, axis = obstacle.edge
    on_level = 0 <= level <= HIGHEST_LEVEL and axis in {WEST_EDGE, NORTH_EDGE}
    return on_level and 0 <= x <= data.width and 0 <= y <= data.height


def _swings_well(obstacle: ObstacleData, tiles: set[Position]) -> bool:
    if obstacle.starts_open is None or obstacle.edge is None:
        return obstacle.starts_open is None and obstacle.swings_into is None
    x, y, level, axis = obstacle.edge
    before = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
    return obstacle.swings_into in tiles.intersection({Position(x, y, level), before})


def _problems_of_links(data: MapData) -> Iterator[str]:
    tiles = {tile.position for tile in data.tiles}
    for number, link in enumerate(data.links):
        if not tiles.issuperset((link.a, link.b)):
            yield f"Link {number} leads to a place that is not on the map."
        if not 0 <= link.cost <= HIGHEST_COST:
            yield f"Link {number} cannot cost {link.cost}."


def _problems_of_buildings(data: MapData) -> Iterator[str]:
    tiles = {tile.position for tile in data.tiles}
    is_door = {obstacle.id: obstacle.starts_open is not None for obstacle in data.obstacles}
    for building in data.structures:
        name = f"The building {building.name!r}"
        links = all(0 <= link < len(data.links) for link in building.links)
        obstacles = is_door.keys() >= set(building.obstacles)
        if not (links and obstacles and tiles.issuperset(building.tiles)):
            yield f"{name} has parts that are not on the map."
        if any(is_door.get(support, True) for support in building.supports):
            yield f"{name} has a support that is a door or not on the map."
        if len(set(building.supports)) != len(building.supports):
            yield f"{name} has the same support twice."
        if not 0 <= building.needs <= len(building.supports):
            yield f"{name} cannot need {building.needs} of {len(building.supports)} supports."


def check_unit(unit: UnitSetup) -> None:
    """Raise a ValueError if a unit, its weapon or a grenade has a number outside its limits."""
    weapon = unit.weapon
    values = [
        ("ID", unit.id, UNKNOWN_UNIT + 1, LARGEST_NUMBER),
        ("hp", unit.hp, 1, HIGHEST_HP),
        ("aim", unit.aim, -HIGHEST_CHANCE, HIGHEST_CHANCE),
        ("sight", unit.sight, 0, FARTHEST_SIGHT),
        ("speed", unit.speed, 0, LARGEST_NUMBER),
        ("aim of its weapon", weapon.aim, -HIGHEST_CHANCE, HIGHEST_CHANCE),
        ("near of its weapon", weapon.near, -HIGHEST_CHANCE, HIGHEST_CHANCE),
        ("far of its weapon", weapon.far, -HIGHEST_CHANCE, HIGHEST_CHANCE),
        ("critical of its weapon", weapon.critical, -HIGHEST_CHANCE, HIGHEST_CHANCE),
        ("damage_high", weapon.damage_high, 0, HIGHEST_HP),
        ("damage_low", weapon.damage_low, 0, weapon.damage_high),
        ("cover_damage", weapon.cover_damage, 0, HIGHEST_HP),
        ("clip", weapon.clip, 0, LARGEST_NUMBER),
        ("actions of its weapon", weapon.actions, 0, LARGEST_NUMBER),
        ("reach of its weapon", weapon.reach, 0, LARGEST_NUMBER),
    ]
    for grenade in unit.grenades:
        values += [
            ("reach of a grenade", grenade.reach, 0, LARGEST_NUMBER),
            ("blast of a grenade", grenade.blast, 0, LARGEST_NUMBER),
            ("damage of a grenade", grenade.damage, 0, HIGHEST_HP),
            ("wall_blast of a grenade", grenade.wall_blast, 0, LARGEST_NUMBER),
            ("wall_damage of a grenade", grenade.wall_damage, 0, HIGHEST_HP),
        ]
    for what, value, least, most in values:
        if not least <= value <= most:
            raise ValueError(f"{unit.name} cannot have {value} as its {what}.")
