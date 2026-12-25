"""Where the camera is, and what it sees."""

from math import cos, dist, radians, sin, tan
from random import Random
from typing import Any, NamedTuple

type Point = tuple[float, float, float]

# As in BattleCamera.cpp: the angle from the left side of the window to the right one, in degrees
WIDTH_OF_VIEW = 60


class View(NamedTuple):
    """As `FView` in BattleCamera.h, with angles in degrees."""

    middle: Point
    yaw: float
    pitch: float
    distance: float

    def as_step(self) -> dict[str, Any]:
        return self._asdict()

    def camera(self) -> Point:
        """Return where the camera is."""
        yaw, pitch = radians(self.yaw), radians(self.pitch)
        ahead = (cos(pitch) * cos(yaw), cos(pitch) * sin(yaw), -sin(pitch))
        x, y, z = (at - part * self.distance for at, part in zip(self.middle, ahead, strict=True))
        return x, y, z

    def on_screen(self, point: Point, size: tuple[int, int]) -> tuple[float, float] | None:
        """Return which pixel shows a point, or None when it is not in a window of this size."""
        yaw, pitch = radians(self.yaw), radians(self.pitch)
        x, y, z = (there - here for there, here in zip(point, self.camera(), strict=True))
        # How far the point is ahead of the camera, to its right and above its middle
        forward = x * cos(yaw) + y * sin(yaw)
        ahead = forward * cos(pitch) - z * sin(pitch)
        right = y * cos(yaw) - x * sin(yaw)
        above = forward * sin(pitch) + z * cos(pitch)
        if ahead <= 0:
            return None
        width, height = size
        scale = width / 2 / tan(radians(WIDTH_OF_VIEW / 2)) / ahead
        across, down = width / 2 + right * scale, height / 2 - above * scale
        return (across, down) if 0 <= across < width and 0 <= down < height else None

    def pixels_per_centimeter(self, point: Point, width: int) -> float:
        """Return how large something at a point is in a window that is this wide."""
        return width / 2 / tan(radians(WIDTH_OF_VIEW / 2)) / dist(self.camera(), point)


def is_in_the_way(box: tuple[Point, Point], start: Point, end: Point) -> bool:
    """Say whether a straight line between two points goes through a box.

    For each axis, this works out which part of the line is between the two sides of the box, from 0
    for the start to 1 for the end. The line goes through the box when these parts have something in
    common.
    """
    first, last = 0.0, 1.0
    for low, high, here, there in zip(*box, start, end, strict=True):
        way = there - here
        if way == 0:
            if not low <= here <= high:
                return False
            continue
        enter, leave = sorted(((low - here) / way, (high - here) / way))
        first, last = max(first, enter), min(last, leave)
    return first <= last


def clear_view(
    point: Point,
    boxes: list[tuple[Point, Point]],
    choose: Random,
    distances: tuple[float, float] = (1000, 2500),
) -> View | None:
    """Find a view on a point with nothing in the way, as low as a player would look if possible."""
    for pitch in [35, 40, 50, 60, 70, 80]:
        for _ in range(20):
            view = View(point, choose.uniform(-180, 180), pitch, choose.uniform(*distances))
            if not any(is_in_the_way(box, view.camera(), point) for box in boxes):
                return view
    return None
