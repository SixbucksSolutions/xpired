"""The battlefield: its current state, with the answers about movement and sight."""

from collections.abc import Iterable
from copy import copy
from typing import override

from xpired.grid import Grid
from xpired.map_data import MapData, ObstacleData
from xpired.paths import Paths
from xpired.rules import RULES, Rules
from xpired.sight import Sight


class BattleMap(Grid):
    def __init__(self, data: MapData, rules: Rules = RULES) -> None:
        super().__init__(data, rules)
        self.paths = Paths(self)
        self.sight = Sight(self)

    @override
    def damage(self, obstacle_id: int, amount: int) -> int:
        left = super().damage(obstacle_id, amount)
        if left == 0:
            self._forget_around(obstacle_id)
        return left

    @override
    def use_door(self, door: int) -> bool:
        is_open = super().use_door(door)
        self._forget_around(door)
        return is_open

    @override
    def collapse(self, number: int) -> tuple[ObstacleData, ...]:
        rubble = super().collapse(number)
        # A collapse is rare, so this starts over instead of working out what stays the same.
        self.paths = Paths(self)
        self.sight = Sight(self)
        return rubble

    def without(self, obstacles: Iterable[int]) -> BattleMap:
        """Return a map where these obstacles are gone, and leave this one as it is.

        `copy` makes a new map that shares every dict and set with this one. So whatever `damage`
        changes in place needs a copy of its own here. The rest, such as the tiles, can be shared.
        `Paths` and `Sight` point back to their map, so the new map needs new ones.
        """
        other = copy(self)
        other.obstacles = dict(self.obstacles)
        other.obstacle_hp = dict(self.obstacle_hp)
        other.open_doors = set(self.open_doors)
        other.blocked = set(self.blocked)
        other.barriers = dict(self.barriers)
        other.paths = Paths(other)
        other.sight = Sight(other)
        for obstacle in obstacles:
            other.damage(obstacle, self.obstacle_hp[obstacle])
        return other

    def _forget_around(self, obstacle_id: int) -> None:
        self.paths.forget()
        self.sight.forget_around(self.edges_of[obstacle_id])
