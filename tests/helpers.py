"""Small battles for testing one rule at a time."""

from xpired.battle import Battle
from xpired.events import FORMAT, BattleStarted, Side, UnitSetup, Weapon
from xpired.grid import (
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
)
from xpired.weapons import RIFLE


def ground(x: int, y: int) -> Position:
    return Position(x, y, 0)


def wall(obstacle_id: int, edge: Edge, height: int, hp: int = 6) -> ObstacleData:
    return ObstacleData(id=obstacle_id, kind="wall", height=height, hp=hp, edges=(edge,), tile=None)


def crate(obstacle_id: int, x: int, y: int, height: int, hp: int = 6) -> ObstacleData:
    edges = (
        Edge(x, y, 0, WEST_EDGE),
        Edge(x + 1, y, 0, WEST_EDGE),
        Edge(x, y, 0, NORTH_EDGE),
        Edge(x, y + 1, 0, NORTH_EDGE),
    )
    return ObstacleData(
        id=obstacle_id,
        kind="crate",
        height=height,
        hp=hp,
        edges=edges,
        tile=ground(x, y),
    )


def field(
    *obstacles: ObstacleData,
    width: int = 12,
    height: int = 12,
    roof: tuple[Position, ...] = (),
    links: tuple[Link, ...] = (),
) -> MapData:
    floors = tuple(ground(x, y) for y in range(height) for x in range(width))
    return MapData(
        name="Test field",
        width=width,
        height=height,
        levels=2,
        ground=("." * width,) * height,
        floors=floors + roof,
        obstacles=obstacles,
        links=links,
    )


def unit(
    unit_id: int, side: Side, position: Position, weapon: Weapon = RIFLE, **changes: int
) -> UnitSetup:
    values = {
        "hp": 5,
        "aim": 70,
        "sight": 10,
        "speed": 12,
        "grenades": 1,
    }
    return UnitSetup(
        id=unit_id,
        name=f"Unit {unit_id}",
        side=side,
        position=position,
        weapon=weapon,
        **(values | changes),
    )


def battle(map_data: MapData, *units: UnitSetup, seed: int = 1, max_turns: int = 10) -> Battle:
    return Battle(
        BattleStarted(format=FORMAT, seed=seed, max_turns=max_turns, map=map_data, units=units)
    )
