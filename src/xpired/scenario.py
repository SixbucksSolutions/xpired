"""The first battle: a farm at night, with four soldiers against five aliens."""

from xpired.events import FORMAT, BattleStarted, Side, UnitSetup, Weapon
from xpired.grid import (
    HIGH,
    LOW,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
)
from xpired.weapons import AUTOCANNON, RIFLE, SHARD_GUN, SHOTGUN, SNIPER_RIFLE

WIDTH = 24
HEIGHT = 20
MAX_TURNS = 20

SOLDIER_START = Position(11, 18, 0)
ALIEN_START = Position(12, 1, 0)


class _MapBuilder:
    def __init__(self) -> None:
        self.floors = {Position(x, y, 0) for y in range(HEIGHT) for x in range(WIDTH)}
        self.obstacles: list[ObstacleData] = []
        self.links: list[Link] = []

    def _add(
        self, kind: str, height: int, hp: int, edges: list[Edge], tile: Position | None
    ) -> None:
        obstacle_id = len(self.obstacles) + 1
        self.obstacles.append(
            ObstacleData(
                id=obstacle_id,
                kind=kind,
                height=height,
                hp=hp,
                edges=tuple(edges),
                tile=tile,
            )
        )

    def block(self, kind: str, height: int, hp: int, x: int, y: int) -> None:
        """Fill one ground tile with something solid."""
        edges = [
            Edge(x, y, 0, WEST_EDGE),
            Edge(x + 1, y, 0, WEST_EDGE),
            Edge(x, y, 0, NORTH_EDGE),
            Edge(x, y + 1, 0, NORTH_EDGE),
        ]
        self._add(kind, height, hp, edges, Position(x, y, 0))

    def wall(self, kind: str, height: int, hp: int, edge: Edge) -> None:
        self._add(kind, height, hp, [edge], None)

    def house(self, left: int, top: int, right: int, bottom: int) -> None:
        """Build a house with windows, two doorways and a flat roof you can stand on."""
        windows = {
            Edge(left + 1, top, 0, NORTH_EDGE),
            Edge(right - 1, top, 0, NORTH_EDGE),
            Edge(left + 1, bottom + 1, 0, NORTH_EDGE),
            Edge(right, bottom + 1, 0, NORTH_EDGE),
            Edge(left, top + 1, 0, WEST_EDGE),
            Edge(right + 1, bottom - 1, 0, WEST_EDGE),
        }
        doorways = {
            Edge(left + 3, bottom + 1, 0, NORTH_EDGE),
            Edge(right + 1, top + 2, 0, WEST_EDGE),
        }
        for level in (0, 1):
            outline = [
                *(
                    Edge(x, y, level, NORTH_EDGE)
                    for y in (top, bottom + 1)
                    for x in range(left, right + 1)
                ),
                *(
                    Edge(x, y, level, WEST_EDGE)
                    for x in (left, right + 1)
                    for y in range(top, bottom + 1)
                ),
            ]
            for edge in outline:
                if level == 1:
                    self.wall("parapet", LOW, 6, edge)
                elif edge in windows:
                    self.wall("window", LOW, 3, edge)
                elif edge not in doorways:
                    self.wall("wall", HIGH, 6, edge)
        self.floors |= {
            Position(x, y, 1) for y in range(top, bottom + 1) for x in range(left, right + 1)
        }


def night_farm() -> MapData:
    farm = _MapBuilder()
    farm.house(9, 7, 15, 11)
    for y in (7, 8, 10, 11):
        farm.wall("wall", HIGH, 6, Edge(12, y, 0, WEST_EDGE))
    farm.links.append(Link(a=Position(8, 10, 0), b=Position(9, 10, 1)))

    for x, y in (
        (3, 4),
        (6, 2),
        (20, 3),
        (18, 6),
        (2, 10),
        (21, 10),
        (4, 15),
        (19, 16),
        (14, 4),
    ):
        farm.block("tree", HIGH, 6, x, y)
    for x, y in (
        (10, 4),
        (9, 4),
        (16, 2),
        (5, 7),
        (12, 14),
        (13, 14),
        (8, 15),
        (17, 13),
        (21, 6),
    ):
        farm.block("hay bale", LOW, 3, x, y)
    for x, y in ((19, 9), (19, 10), (19, 11)):
        farm.block("tractor", HIGH, 12, x, y)
    for x in (2, 3, 4, 5):
        farm.wall("stone wall", LOW, 6, Edge(x, 12, 0, NORTH_EDGE))
    for x in (17, 18, 19, 20, 21):
        farm.wall("stone wall", LOW, 6, Edge(x, 15, 0, NORTH_EDGE))
    for x in (1, 2, 3, 4):
        farm.wall("stone wall", LOW, 6, Edge(x, 7, 0, NORTH_EDGE))
    return MapData(
        name="Night farm",
        width=WIDTH,
        height=HEIGHT,
        levels=2,
        floors=tuple(sorted(farm.floors, key=lambda p: (p.level, p.y, p.x))),
        obstacles=tuple(farm.obstacles),
        links=tuple(farm.links),
    )


def _soldier(unit_id: int, name: str, x: int, weapon: Weapon) -> UnitSetup:
    return UnitSetup(
        id=unit_id,
        name=name,
        side="soldiers",
        position=Position(x, SOLDIER_START.y, 0),
        hp=5,
        aim=70,
        sight=9,
        speed=12,
        grenades=1,
        weapon=weapon,
    )


def _alien(unit_id: int, name: str, x: int) -> UnitSetup:
    return UnitSetup(
        id=unit_id,
        name=name,
        side="aliens",
        position=Position(x, ALIEN_START.y, 0),
        hp=4,
        aim=65,
        sight=11,
        speed=14,
        grenades=0,
        weapon=SHARD_GUN,
    )


def night_farm_battle(seed: int) -> BattleStarted:
    return BattleStarted(
        format=FORMAT,
        seed=seed,
        max_turns=MAX_TURNS,
        map=night_farm(),
        units=(
            _soldier(1, "Vega", 9, SHOTGUN),
            _soldier(2, "Kowalski", 11, AUTOCANNON),
            _soldier(3, "Okafor", 13, RIFLE),
            _soldier(4, "Lindqvist", 15, SNIPER_RIFLE),
            _alien(5, "Lurker A", 5),
            _alien(6, "Lurker B", 8),
            _alien(7, "Lurker C", 11),
            _alien(8, "Lurker D", 14),
            _alien(9, "Lurker E", 18),
        ),
    )


def starting_area(side: Side) -> Position:
    return SOLDIER_START if side == "soldiers" else ALIEN_START
