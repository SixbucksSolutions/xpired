"""Say whether the things on the screen of the game are where they have to be.

The game says of each basic shape on its screen where it is (BattleScene.h). What has to be there
comes from the scene that a program outside gets, and all sizes here are worked out from that alone.
So a mistake in how the game draws cannot be in both.
"""

import json
from collections import defaultdict
from collections.abc import Callable
from typing import Any

# The person plays this team.
TEAM = "soldiers"

# In centimeters, as in BattleScene.h
TILE, STEP = 200, 30
STOREY = 8
# A wall is this much lower than it is, so that nobody sees it through the floor above.
BELOW_FLOOR = 6
# For everything that has been rounded, and for the gaps between tiles
CLOSE = 3
THICKEST_WALL = 20
FLATTEST_LIVING = 100
# How bright a tile out of view may be, compared with the same one in view
MOST_OUT_OF_VIEW = 0.7

type Thing = dict[str, Any]
type Key = tuple[str, str]
type Box = tuple[tuple[float, float, float], tuple[float, float, float]]
# Every color that something had. The same kind of thing has to look the same everywhere.
type Colors = dict[tuple[object, ...], set[str]]

KEYS = {
    "tiles": "at",
    "obstacles": "id",
    "links": "number",
    "buildings": "number",
    "units": "id",
    "markers": "unit",
}


class ScreenError(Exception):
    """What is on the screen is not what should be there."""


def expect(is_right: object, text: str) -> None:
    if not is_right:
        raise ScreenError(text)


def middle_of(at: list[int], height: float) -> tuple[float, float, float]:
    return ((at[0] + 0.5) * TILE, (at[1] + 0.5) * TILE, height * STEP)


def around(pieces: list[Thing]) -> Box:
    """Return the smallest box around some pieces."""
    low = tuple(min(piece["box"][axis] for piece in pieces) for axis in range(3))
    high = tuple(max(piece["box"][axis + 3] for piece in pieces) for axis in range(3))
    return (low[0], low[1], low[2]), (high[0], high[1], high[2])


def is_close(one: float, other: float) -> bool:
    return abs(one - other) <= CLOSE


def expect_middle(box: Box, at: list[int]) -> None:
    x, y, _ = middle_of(at, 0)
    low, high = box
    is_there = is_close((low[0] + high[0]) / 2, x) and is_close((low[1] + high[1]) / 2, y)
    expect(is_there, "it is not in the middle of its tile")


# One function for each kind of thing. Each gets the thing from outside, and its pieces from the
# screen.


def expect_one_on_each(pieces: list[Thing], tiles: list[list[int]]) -> None:
    """Compare without an order, because the pieces of a thing come in any."""
    expect(len(pieces) == len(tiles), "it does not have one piece for each tile")
    ordered = sorted(pieces, key=lambda piece: (piece["box"][2], piece["box"][1], piece["box"][0]))
    # By level, then from north to south, and from west to east
    for piece, at in zip(ordered, sorted(tiles, key=lambda at: at[::-1]), strict=True):
        expect_middle(around([piece]), at)


def check_tile(tile: Thing, pieces: list[Thing], colors: Colors) -> None:
    # On a slope, a second piece lies on the first one.
    pieces = sorted(pieces, key=lambda piece: piece["box"][5])
    low, high = around(pieces[:1])
    x, y, level = tile["at"]
    ends = [(low[0], x), (high[0], x + 1), (low[1], y), (high[1], y + 1)]
    expect(all(is_close(end, number * TILE) for end, number in ends), "it is not on its tile")
    expect(level == 0 or low[2] > high[2] - STEP, "a floor is too thick")
    # In the order north, east, south and west
    tops = [tile["height"] + tile["rise"] / 2] * 4
    if tile["rise"]:
        tops[tile["up"]] = tile["height"] + tile["rise"]
        tops[(tile["up"] + 2) % 4] = tile["height"]
    is_right = all(
        is_close(is_there, top * STEP)
        for is_there, top in zip(pieces[-1]["top"], tops, strict=True)
    )
    expect(
        is_right, f"its sides are {pieces[-1]['top']} high, and not {[top * STEP for top in tops]}"
    )
    for piece in pieces:
        colors["tile", tile["terrain"], tile["in_view"]].add(piece["color"])


def check_obstacle(obstacle: Thing, pieces: list[Thing], colors: Colors) -> None:
    foot, top = obstacle["foot"] * STEP, obstacle["top"] * STEP
    box = around(pieces)
    expect(is_close(box[0][2], foot), "it does not begin at its foot")
    if top > foot:
        tops = [piece["box"][5] for piece in pieces]
        expect(
            any(is_close(each, top - BELOW_FLOOR) for each in tops), "it does not end at its top"
        )
    expect(box[1][2] > foot, "it is flat")
    if obstacle["edge"]:
        check_edge(obstacle, box)
    else:
        expect_one_on_each(pieces, obstacle["tiles"])
        for piece in pieces:
            expect(piece["box"][3] - piece["box"][0] <= TILE, "it is wider than its tile")
    for piece in pieces:
        colors["obstacle", obstacle["kind"]].add(piece["color"])


def check_edge(obstacle: Thing, box: Box) -> None:
    x, y, _, axis = obstacle["edge"]
    low, high = box
    # `across` goes from one tile to the other: that is X for a west side, and Y for a north side.
    across, along = (0, 1) if axis == 0 else (1, 0)
    line, start = (x, y) if axis == 0 else (y, x)
    if obstacle["is_open"]:
        tile = obstacle["swings_into"][across]
        is_there = is_close(low[across], tile * TILE) and is_close(high[across], (tile + 1) * TILE)
        expect(is_there, "an open door is not in the tile that it swings into")
        expect(high[along] - low[along] <= THICKEST_WALL, "an open door is not turned")
        is_there = start * TILE - CLOSE <= low[along] and high[along] <= (start + 1) * TILE + CLOSE
        expect(is_there, "an open door is not beside its opening")
        return
    is_there = is_close(low[along], start * TILE) and is_close(high[along], (start + 1) * TILE)
    expect(is_there, "it is not along its edge")
    expect(is_close((low[across] + high[across]) / 2, line * TILE), "it is not on its edge")
    expect(high[across] - low[across] <= THICKEST_WALL, "it is too thick")


def check_link(link: Thing, pieces: list[Thing], _colors: Colors) -> None:
    low, high = around(pieces)
    heights = sorted(end["height"] * STEP for end in (link["a"], link["b"]))
    expect(is_close(low[2], heights[0]), "it does not begin on its lower tile")
    expect(is_close(high[2], heights[1]), "it does not end on its higher tile")
    ends = [middle_of(link[end]["at"], 0) for end in ("a", "b")]
    for axis in range(2):
        nearest, farthest = sorted(end[axis] for end in ends)
        is_between = nearest - TILE / 2 <= low[axis] and high[axis] <= farthest + TILE / 2
        expect(is_between, "it is not between its two tiles")


def check_building(building: Thing, pieces: list[Thing], _colors: Colors) -> None:
    if building["falls_after_turn_of"] is None:
        expect(not pieces, "there is a warning, and it does not fall")
        return
    expect_one_on_each(pieces, building["tiles"])


def check_unit(unit: Thing, pieces: list[Thing], colors: Colors) -> None:
    box = around(pieces)
    expect_middle(box, unit["at"])
    feet = unit["height"] * STEP
    expect(is_close(box[0][2], feet), f"the feet are at {box[0][2]}, and not at {feet}")
    is_lying = box[1][2] - feet < FLATTEST_LIVING
    expect(is_lying == unit["is_dead"], "somebody dead stands, or somebody living lies")
    body = min(pieces, key=lambda piece: piece["box"][2])["color"]
    colors["unit", unit["team"], unit["is_dead"]].add(body)
    # The sign for overwatch is the only piece with another color.
    signs = {piece["color"] for piece in pieces} - {body}
    expect(bool(signs) == unit["overwatch"], "the sign for overwatch is wrong")


def label_of(name: str, thing: Thing) -> list[str]:
    """Return everything that the text above a thing has to say, or nothing when it has none."""
    if name == "units" and not thing["is_dead"]:
        level = thing["at"][2]
        says = [thing["name"], f"{thing['hp']}/{thing['full_hp']}"]
        says += [f"floor {level}"] if level else []
        return says + (["on overwatch"] if thing["overwatch"] else [])
    if name == "markers":
        return [thing["name"], "was here"]
    if name == "buildings" and thing["falls_after_turn_of"]:
        return [thing["name"], "about to collapse"]
    return []


def check_marker(marker: Thing, pieces: list[Thing], colors: Colors) -> None:
    box = around(pieces)
    expect_middle(box, marker["at"])
    expect(is_close(box[0][2], marker["height"] * STEP), "it is at the wrong height")
    colors["marker", marker["team"]].update(piece["color"] for piece in pieces)


CHECKS: dict[str, Callable[[Thing, list[Thing], Colors], None]] = {
    "tiles": check_tile,
    "obstacles": check_obstacle,
    "links": check_link,
    "buildings": check_building,
    "units": check_unit,
    "markers": check_marker,
}


def key_of(name: str, key: object) -> Key:
    return name, json.dumps(key)


def level_of(name: str, thing: Thing) -> int:
    """Return the floor that a thing belongs to. Units and markers are never hidden."""
    if name == "tiles":
        return thing["at"][2]
    if name == "obstacles":
        return (thing["edge"] or thing["tiles"][0])[2]
    if name == "links":
        return min(thing["a"]["at"][2], thing["b"]["at"][2])
    return 0


def compare(screen: Thing, scene: Thing, colors: Colors) -> None:
    """Raise `Wrong` when something on the screen is not as in the scene."""
    on_screen: dict[Key, list[Thing]] = defaultdict(list)
    for piece in screen["pieces"]:
        on_screen[key_of(piece["list"], piece["key"])].append(piece)
    labels: dict[Key, str] = {}
    for each in screen["labels"]:
        name, _, key = each["thing"].partition(" ")
        labels[key_of(name, json.loads(key))] = each["label"]
    for unit in scene["units"]:
        poles = on_screen.pop(key_of("poles", unit["id"]), [])
        is_hidden = not unit["is_dead"] and unit["at"][2] > screen["highest_level"]
        expect(len(poles) == is_hidden, f"the pole under {unit} is wrong: {poles}")
        for pole in poles:
            expect_middle(around([pole]), unit["at"])
            expect(
                is_close(pole["box"][5], unit["height"] * STEP), "a pole does not end at the feet"
            )
    ring = [key for key in on_screen if key[0] == "ring"]
    expect(len(ring) <= 1, "more than one unit is chosen")
    for key in ring:
        del on_screen[key]
        chosen = [unit for unit in scene["units"] if json.dumps(unit["id"]) == key[1]]
        expect(chosen and not chosen[0]["is_dead"], "somebody is chosen who is not there")
        expect(chosen[0]["team"] == TEAM, "an enemy is chosen")
    for name, check in CHECKS.items():
        for thing in scene[name]:
            key = key_of(name, thing[KEYS[name]])
            pieces = on_screen.pop(key, [])
            expect(pieces or name == "buildings", f"{key} is missing: {thing}")
            try:
                check(thing, pieces, colors)
            except ScreenError as wrong:
                raise ScreenError(
                    f"{key}: {wrong}. It should be {thing}, and is {pieces}"
                ) from None
            label = labels.pop(key, "").split("  ")
            says = label_of(name, thing)
            is_said = " ".join(label) == " ".join(says)
            expect(is_said, f"the text above {key} is {label}, and should be {says}")
            if name != "buildings":
                is_shown = level_of(name, thing) <= screen["highest_level"]
                is_right = all(piece["shown"] == is_shown for piece in pieces)
                expect(is_right, f"{key} is hidden and should not be, or the other way around")
    expect(not labels, f"there is text above nothing: {labels}")
    expect(not on_screen, f"nobody knows what this is: {list(on_screen)[:3]}")


def brightness(color: str) -> int:
    return sum(bytes.fromhex(color))


def check_colors(colors: Colors) -> None:
    for what, seen in colors.items():
        expect(len(seen) == 1, f"{what} has more than one color: {seen}")
    for (what, *rest), seen in colors.items():
        dark = colors.get((what, *rest[:-1], False))
        if what == "tile" and rest[-1] and dark:
            is_darker = brightness(min(dark)) < MOST_OUT_OF_VIEW * brightness(min(seen))
            expect(is_darker, f"{rest[0]} is not darker out of view")
