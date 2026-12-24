"""Small battles for testing one rule at a time."""

from collections.abc import Callable
from dataclasses import replace

from xpired.battle import Battle
from xpired.drawing import GRASS, LADDER_COST, ROOF, TERRAIN
from xpired.events import FORMAT, BattleStarted, Side, UnitSetup, Weapon
from xpired.map_data import (
    ANYTHING,
    HIGH,
    HIGH_COVER,
    LOW_COVER,
    STOREY,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
    Tile,
)
from xpired.rules import RULES, Rules
from xpired.weapons import FRAG, RIFLE


def ground(x: int, y: int) -> Position:
    return Position(x, y, 0)


def wall(
    obstacle_id: int, edge: Edge, height: int, hp: int = 6, toughness: int = ANYTHING
) -> ObstacleData:
    return _obstacle(obstacle_id, edge, height, hp, toughness)


def door(
    obstacle_id: int,
    edge: Edge,
    height: int = HIGH,
    toughness: int = ANYTHING,
    *,
    is_open: bool = False,
) -> ObstacleData:
    """Put a door on an edge. It swings to the south or east."""
    closed = wall(obstacle_id, edge, height, toughness=toughness)
    space = Position(edge.x, edge.y, edge.level)
    return replace(closed, kind="door", crossable=True, starts_open=is_open, swings_into=space)


def pane(obstacle_id: int, edge: Edge, hp: int = 1) -> ObstacleData:
    """Put a glass wall on an edge.

    Its height of 0 does not mean that it is flat. It means that people can see through it.
    """
    solid = wall(obstacle_id, edge, 0, hp)
    return replace(solid, kind="glass wall", crossable=False, cover=0, glass=True)


def crate(obstacle_id: int, x: int, y: int, height: int, hp: int = 6) -> ObstacleData:
    return _obstacle(obstacle_id, ground(x, y), height, hp, ANYTHING)


def _obstacle(
    obstacle_id: int, place: Position | Edge, height: int, hp: int, toughness: int
) -> ObstacleData:
    return ObstacleData(
        id=obstacle_id,
        kind="crate" if isinstance(place, Position) else "wall",
        height=height,
        crossable=height < HIGH,
        cover=HIGH_COVER if height >= HIGH else LOW_COVER,
        hp=hp,
        toughness=toughness,
        glass=False,
        starts_open=None,
        swings_into=None,
        tiles=(place,) if isinstance(place, Position) else (),
        edge=place if isinstance(place, Edge) else None,
    )


def ladder(a: Position, b: Position) -> Link:
    return Link(a=a, b=b, kind="ladder", cost=LADDER_COST)


def field(
    *obstacles: ObstacleData,
    width: int = 12,
    height: int = 12,
    roof: tuple[Position, ...] = (),
    links: tuple[Link, ...] = (),
) -> MapData:
    """Make a flat field of grass. The tiles in `roof` hang in the air above it, on level 1.

    Nothing carries them, and no rule asks for that. So a test can put people upstairs without a
    house.
    """
    places = [(x, y) for y in range(height) for x in range(width)]
    return MapData(
        name="Test field",
        width=width,
        height=height,
        terrain=(TERRAIN[GRASS], TERRAIN[ROOF]),
        tiles=(
            *(Tile(x, y, 0, GRASS, 0) for x, y in places),
            *(Tile(x, y, 1, ROOF, STOREY) for x, y in places if Position(x, y, 1) in roof),
        ),
        obstacles=obstacles,
        links=links,
        structures=(),
    )


def with_tiles(data: MapData, change: Callable[[Tile], Tile]) -> MapData:
    return replace(data, tiles=tuple(map(change, data.tiles)))


def unit(
    unit_id: int,
    side: Side,
    position: Position,
    weapon: Weapon = RIFLE,
    **changes: int,
) -> UnitSetup:
    values = {
        "hp": 5,
        "aim": 70,
        "sight": 10,
        "speed": 12,
    }
    return UnitSetup(
        id=unit_id,
        name=f"Unit {unit_id}",
        side=side,
        position=position,
        weapon=weapon,
        grenades=(FRAG,),
        **(values | changes),
    )


def battle(
    map_data: MapData,
    *units: UnitSetup,
    seed: int = 1,
    max_turns: int = 10,
    rules: Rules = RULES,
) -> Battle:
    return Battle(
        BattleStarted(
            format=FORMAT,
            seed=str(seed),
            max_turns=max_turns,
            rules=rules,
            map=map_data,
            units=units,
        )
    )
