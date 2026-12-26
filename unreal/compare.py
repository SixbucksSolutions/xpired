"""Say whether the things on the screen of the game are where they have to be.

The game says of each basic shape on its screen where it is (BattleScene.h). What has to be there
comes from the scene that a program outside gets, and all sizes here are worked out from that alone.
So a mistake in how the game draws cannot be in both.
"""

import json
from collections import defaultdict
from collections.abc import Callable
from math import dist
from statistics import mean
from typing import Any, NamedTuple

from contrast import color_of, luminance

# The person plays this team.
TEAM = "soldiers"

# In centimeters, as in BattleScene.h
TILE, STEP = 200, 30
# What one sees of stairs that end as high as the floor that they lead to
THRESHOLD = 6
STOREY = 8
# A wall is this much lower than it is, so that nobody sees it through the floor above.
BELOW_FLOOR = 6
# For everything that has been rounded
CLOSE = 3
# The number of the axis Z
UP = 2
THICKEST_WALL = 20
FLATTEST_LIVING = 100
# How bright a tile out of view may be, compared with the same one in view
MOST_OUT_OF_VIEW = 0.7
# How bright the dead may be, compared with the living of their team
MOST_DEAD = 0.5

# As in Styles.h. test_unreal.py compares all of these with docs/colors.md.
TEAM_COLORS = {"soldiers": "A9D5FB", "aliens": "FC2A2D"}
DARK, WHITE = "080A0E", "F9F9F9"
# What lies on each tile of a building that is about to collapse: a dark plate with stripes
PIECES_OF_A_WARNING = 4
# Four posts at the corners of a building, and four bars between them
BARS = 8
YELLOW = "FECF3F"
# How wide the frame on a tile is, compared with the tile
WIDE, NARROW = 0.88, 0.7
# In centimeters: how wide the ring around who is chosen is. Then of each bar that shows cover: how
# far it is from the middle of the tile, how long it is, and how high for each percent that the
# cover takes off
RING = 140
TO_COVER, COVER_LENGTH, COVER_HEIGHT = 82, 100, 1.25
# From the middle of a tile to its north, east, south and west side, as X and Y
SIDES: list[tuple[int, int]] = [(0, -1), (1, 0), (0, 1), (-1, 0)]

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


class Look(NamedTuple):
    """How a frame on a tile looks."""

    color: str
    # How wide it is, compared with the tile
    part: float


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
    expect(len(pieces) == 1, "it is not one piece")
    low, high = around(pieces)
    x, y, level = tile["at"]
    ends = [(low[0], x), (high[0], x + 1), (low[1], y), (high[1], y + 1)]
    expect(all(is_close(end, number * TILE) for end, number in ends), "it is not on its tile")
    lowest = tile["height"] * STEP
    expect(level == 0 or low[2] > lowest - STEP, "a floor is too thick")
    # In the order north, east, south and west
    tops = [tile["height"] + tile["rise"] / 2] * 4
    if tile["rise"]:
        tops[tile["up"]] = tile["height"] + tile["rise"]
        tops[(tile["up"] + 2) % 4] = tile["height"]
    is_right = all(
        is_close(is_there, top * STEP) for is_there, top in zip(pieces[0]["top"], tops, strict=True)
    )
    expect(
        is_right, f"its sides are {pieces[0]['top']} high, and not {[top * STEP for top in tops]}"
    )
    colors["tile", tile["terrain"], tile["in_view"]].add(pieces[0]["color"])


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
    seen = {piece["color"] for piece in pieces}
    if obstacle["is_open"] is not None and top > foot:
        expect(DARK in seen, "it is a door without a handle")
    colors["obstacle", obstacle["kind"], obstacle["in_view"]].update(seen - {DARK})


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
    top = max(heights[1], heights[0] + THRESHOLD)
    expect(is_close(high[2], top), "it does not end on its higher tile")
    ends = [middle_of(link[end]["at"], 0) for end in ("a", "b")]
    for axis in range(2):
        nearest, farthest = sorted(end[axis] for end in ends)
        is_between = nearest - TILE / 2 <= low[axis] and high[axis] <= farthest + TILE / 2
        expect(is_between, "it is not between its two tiles")


def check_building(building: Thing, pieces: list[Thing], _colors: Colors) -> None:
    if building["falls_after_turn_of"] is None:
        expect(not pieces, "there is a warning, and it does not fall")
        return
    for x, y, level in building["tiles"]:
        here = [piece for piece in pieces if is_on_tile(piece, x, y, level)]
        expect(len(here) == PIECES_OF_A_WARNING, f"the warning on {[x, y, level]} is wrong")
    on_tiles = PIECES_OF_A_WARNING * len(building["tiles"])
    # The posts and bars are not hidden together with the floors.
    bars = [piece for piece in pieces if piece["shown"] and piece["box"][5] > highest_of(building)]
    check_bars(bars, building)
    expect(len(pieces) == on_tiles + BARS, "it warns elsewhere too")


def highest_of(building: Thing) -> float:
    """Return how high the highest floor of a building could be at most, in centimeters."""
    return max(level for _, _, level in building["tiles"]) * STOREY * STEP + STEP


def check_bars(bars: list[Thing], building: Thing) -> None:
    """Check that the bars go around all tiles of a building, and higher than its roof."""
    expect(len(bars) == BARS, f"{len(bars)} bars are around the {building['name']}")
    expect({bar["color"] for bar in bars} == {YELLOW}, "a bar has the wrong color")
    low, high = around(bars)
    for axis in (0, 1):
        ends = [at[axis] * TILE for at in building["tiles"]]
        is_around = low[axis] <= min(ends) and high[axis] >= max(ends) + TILE
        expect(is_around, f"the bars do not go around the {building['name']}")


def is_on_tile(piece: Thing, x: int, y: int, level: int) -> bool:
    low, high = around([piece])
    is_there = x * TILE <= low[0] <= high[0] <= (x + 1) * TILE
    is_there = is_there and y * TILE <= low[1] <= high[1] <= (y + 1) * TILE
    return is_there and level * STOREY <= low[2] / STEP + 1 < (level + 1) * STOREY


def lines_of(team: str, *, is_marker: bool) -> list[str]:
    """Return the colors of the lines around a figure, from the inner one to the outer one."""
    if is_marker:
        return [TEAM_COLORS[team], *lines_of(team, is_marker=False)]
    return [DARK] if team == TEAM else [WHITE, DARK]


def check_lines(pieces: list[Thing], outlines: list[Thing], lines: list[str]) -> None:
    """Check all lines around a figure, and that nothing else is around it."""
    # The sign for overwatch has only the dark one.
    signs = [piece for piece in pieces if piece["color"] == WHITE]
    inner = [piece for piece in pieces if piece["color"] != WHITE]
    for color in lines:
        around_it = [line for line in outlines if line["color"] == color]
        check_outlines(inner + (signs if color == DARK else []), around_it)
        inner = around_it
    others = {line["color"] for line in outlines} - set(lines)
    expect(not others, f"it has lines in the colors {others}")


def top_and_middle(piece: Thing) -> tuple[float, float, float]:
    west, north, _, east, south, top = piece["box"]
    return top, west + east, north + south


def check_outlines(pieces: list[Thing], outlines: list[Thing]) -> None:
    """Check that there is a line around every piece of a figure."""
    expect(len(pieces) == len(outlines), "it does not have one outline for each piece")
    # From the lowest one up, because they come in any order
    pairs = zip(*(sorted(each, key=top_and_middle) for each in (pieces, outlines)), strict=True)
    for piece, outline in pairs:
        low, high = piece["box"][:3], piece["box"][3:]
        # All around, and above it. It stands on the same ground.
        is_around = all(outline["box"][axis] < low[axis] for axis in (0, 1)) and all(
            outline["box"][axis + 3] > high[axis] for axis in range(3)
        )
        expect(is_around, "an outline does not go around its piece")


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


def heights_at(tile: Thing, x: float, y: float) -> float:
    """Return how high the ground is at a point, in centimeters from the middle of a tile."""
    up: int = tile["up"]
    across, down = SIDES[up]
    return (tile["height"] + tile["rise"] * (0.5 + (across * x + down * y) / TILE)) * STEP


def check_cover(unit: Thing, tile: Thing, bars: list[Thing], outlines: list[Thing]) -> None:
    """Check that each side with cover has a bar, as high as what it takes off, and no other has."""
    middle = middle_of(unit["at"], 0)
    wanted = [(side, percent) for side, percent in enumerate(unit["cover"]) if percent]
    expect(len(bars) == len(wanted), f"{len(bars)} sides show cover, and not those of {wanted}")
    for side, percent in wanted:
        x, y = (part * TO_COVER for part in SIDES[side])
        there = [bar for bar in bars if is_middle(bar, (middle[0] + x, middle[1] + y))]
        expect(len(there) == 1, f"no bar is on the side {side}, where it has cover")
        low, high = around(there)
        along = 1 if SIDES[side][0] else 0
        expect(is_close(high[along] - low[along], COVER_LENGTH), "a bar has the wrong length")
        # The ground at both ends of the bar
        half = COVER_LENGTH / 2
        ends = [(x, y + end) if along else (x + end, y) for end in (-half, half)]
        grounds = sorted(heights_at(tile, *end) for end in ends)
        expect(is_close(low[UP], grounds[0]), "a bar is not on the ground")
        expect(is_close(high[UP] - grounds[1], percent * COVER_HEIGHT), "a bar has a wrong height")
    if wanted:
        expect({bar["color"] for bar in bars} == {TEAM_COLORS[unit["team"]]}, "a wrong color")
        check_lines(bars, outlines, lines_of(unit["team"], is_marker=False))


def is_middle(piece: Thing, at: tuple[float, float]) -> bool:
    low, high = around([piece])
    return all(is_close((low[axis] + high[axis]) / 2, at[axis]) for axis in (0, 1))


def label_of(name: str, thing: Thing) -> list[str]:
    """Return everything that the text above a thing has to say, or nothing when it has none."""
    if name == "units" and not thing["is_dead"]:
        level = thing["at"][2]
        says = [thing["name"]] + ([f"floor {level}"] if level else [])
        return says + (["on overwatch"] if thing["overwatch"] else [])
    if name == "markers":
        return [thing["name"], "was here"]
    if name == "buildings" and thing["falls_after_turn_of"]:
        return [thing["name"], f"collapses when the {thing['falls_after_turn_of']} end their turn"]
    return []


def check_marker(marker: Thing, pieces: list[Thing], _colors: Colors) -> None:
    box = around(pieces)
    expect_middle(box, marker["at"])
    expect(is_close(box[0][2], marker["height"] * STEP), "it is at the wrong height")
    expect({piece["color"] for piece in pieces} == {DARK}, "it is not dark inside")
    expect(len(pieces) == 1, "it has more than one shape, whose lines would cross")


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


def check_signs(on_screen: dict[Key, list[Thing]], scene: Thing, highest: int) -> None:
    """Check the poles under units and the ring under one of them, and take them away."""
    for (name, key), pieces in on_screen.items():
        # The ring lies on the ground, and looks up.
        for low, high in (around([piece]) for piece in pieces if name != "ring"):
            is_solid = all(there - here >= 1 for here, there in zip(low, high, strict=True))
            expect(is_solid, f"nobody can see a part of {name} {key}, because it is flat")
    for unit in scene["units"]:
        poles = on_screen.pop(key_of("poles", unit["id"]), [])
        is_hidden = not unit["is_dead"] and unit["at"][2] > highest
        expect(len(poles) == is_hidden, f"the pole under {unit} is wrong: {poles}")
        for pole in poles:
            expect_middle(around([pole]), unit["at"])
            expect(
                is_close(pole["box"][5], unit["height"] * STEP), "a pole does not end at the feet"
            )
    ring = [key for key in on_screen if key[0] == "ring"]
    expect(len(ring) <= 1, "more than one unit is chosen")
    for key in ring:
        pieces = on_screen.pop(key)
        chosen = [unit for unit in scene["units"] if json.dumps(unit["id"]) == key[1]]
        expect(chosen and not chosen[0]["is_dead"], "somebody is chosen who is not there")
        expect(chosen[0]["team"] == TEAM, "an enemy is chosen")
        check_ring(pieces, next(t for t in scene["tiles"] if t["at"] == chosen[0]["at"]))


def check_ring(pieces: list[Thing], tile: Thing) -> None:
    """Check that the ring lies around somebody's feet, on the ground."""
    low, high = around(pieces)
    expect_middle((low, high), tile["at"])
    expect(is_close(high[0] - low[0], RING), "the ring is too wide")
    expect({piece["color"] for piece in pieces} == {WHITE}, "the ring has the wrong color")
    up: int = tile["up"]
    across, down = (part * RING / 2 for part in SIDES[up])
    ends = heights_at(tile, -across, -down), heights_at(tile, across, down)
    # A little above the ground, on which it would flicker
    is_right = all(
        0 < there - end <= 2 * CLOSE for there, end in zip((low[UP], high[UP]), ends, strict=True)
    )
    expect(is_right, f"the ring goes from {low[UP]} to {high[UP]}, and not from {ends}")


# In centimeters, how far the ball at the end of a shot can reach beyond it
END_OF_SHOT = 30


def check_effect(event: Thing, pieces: list[Thing], scene: Thing) -> None:
    """Check the line of a shot and the flash of an explosion. No other event has anything."""
    heights = {tuple(tile["at"]): tile["height"] + tile["rise"] / 2 for tile in scene["tiles"]}

    def is_there(at: list[int]) -> bool:
        x, y, z = middle_of(at, heights[tuple(at)])
        # Where people hold a weapon, above the ground and below their heads
        middles = [tuple(map(mean, zip(*around([piece]), strict=True))) for piece in pieces]
        return any(dist((x, y, z + 90), middle) <= STEP + CLOSE for middle in middles)

    if event["type"] == "shot_fired":
        ends = [middle_of(event[end], heights[tuple(event[end])]) for end in ("start", "end")]
        low, high = around(pieces) if pieces else ((0, 0, 0), (0, 0, 0))
        for axis in range(3):
            first, last = sorted(end[axis] for end in ends)
            above = 120 if axis == UP else 0
            # There is a small ball at the end, which reaches beyond it.
            before, after = first + above - low[axis], high[axis] - last - above
            is_right = 0 <= before <= END_OF_SHOT and 0 <= after <= END_OF_SHOT
            expect(is_right, "the line of a shot does not go from its start to its end")
        expect(is_there(event["end"]), "a shot does not flash where it ends")
    elif event["type"] == "grenade_exploded":
        tiles = [at for at in event["tiles"] if tuple(at) in heights]
        expect(all(map(is_there, tiles)), "an explosion does not flash on each of its tiles")
        expect(len(pieces) == len(tiles), "an explosion flashes elsewhere too")
    elif event["type"] == "unit_revealed":
        expect(is_there(event["at"]) and len(pieces) == 1, "nothing flashes where the event says")
    else:
        expect(not pieces, f"something flashes, and there is only {event['type']}")


def check_frames(pieces: list[Thing], wanted: list[Any], scene: Thing, look: Look) -> None:
    """Check that there is a frame on each of these tiles, and nowhere else."""
    tiles = {json.dumps(tile["at"]): tile for tile in scene["tiles"]}
    frames = {json.dumps(piece["key"]): piece for piece in pieces}
    expect(len(frames) == len(pieces), "a tile has two frames")
    keys = {json.dumps(at) for at in wanted} & tiles.keys()
    expect(frames.keys() == keys, f"these frames are wrong: {frames.keys() ^ keys}")
    for key, frame in frames.items():
        tile = tiles[key]
        low, high = around([frame])
        expect_middle((low, high), tile["at"])
        expect(is_close(high[0] - low[0], TILE * look.part), f"the frame on {key} is too wide")
        # It lies on the slope, and does not reach the edges of the tile.
        middle, half = tile["height"] + tile["rise"] / 2, tile["rise"] * look.part / 2
        ends = (middle - half) * STEP, (middle + half) * STEP
        is_right = all(map(is_close, (low[UP], high[UP]), ends, strict=True))
        expect(is_right, f"the frame on {key} is not on the ground")
        expect(frame["color"] == look.color, "a frame has the wrong color")


def check_buttons(
    state: Thing, choices: Thing | None, *, is_aiming: bool = False, is_asked: bool = False
) -> None:
    more = {"Y"} if is_asked else set[str]()
    buttons = {"N", "L", "F", "Escape"} | more
    if choices:
        buttons |= {"Enter", "Tab"}
        can = {"R": choices["reload"], "O": choices["overwatch"], "G": choices["throws"]}
        buttons |= {key for key, is_there in can.items() if is_there}
    # Whether there is something to show with J depends on what has happened.
    seen = [key for key in state["buttons"] if key != "J"]
    expect(sorted(seen) == sorted(buttons), f"the buttons are {seen}, and not {sorted(buttons)}")
    check_no_and_back(state, is_aiming=is_aiming, is_asked=is_asked)


def check_no_and_back(state: Thing, *, is_aiming: bool, is_asked: bool) -> None:
    """Check the two keys that do something else while the player aims or has to answer."""
    for text, is_there in {
        "No": is_asked,
        "New battle": not is_asked,
        "Back": is_aiming or is_asked,
        "Quit": not is_aiming and not is_asked,
    }.items():
        expect((text in state["texts"]) == is_there, f"the button {text!r} is wrong")


def check_texts(state: Thing) -> None:
    """Check that what the game wants to say is drawn too, on however many lines."""
    drawn = " ".join(state["texts"])
    for what in ("news", "supplies"):
        expect(state[what] in drawn, f"the window does not say {state[what]!r}")
    # Nobody has a label who is outside of the window, or who has no room for one.
    for each in state["labels"]:
        if each["label"] in state["texts"] and each["odds"]:
            expect(each["odds"] in state["texts"], f"{each['odds']!r} is not above {each['label']}")


def check_question(state: Thing) -> None:
    """Check that a question does not cover the middle, where what it is about mostly is."""
    left, top, right, bottom = state["news_plate"]
    wide, high = state["window"]
    is_inside = left >= 0 and top >= 0 and right <= wide and bottom <= high
    is_beside = left > wide / 2 or top > high / 2
    expect(is_inside and is_beside, f"the question is at {state['news_plate']} of {wide} x {high}")


def listed(names: list[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def ours_in_danger(scene: Thing, preview: Thing) -> list[str]:
    """Name everybody of the player's team in a building that a grenade would make collapse."""
    falling = [each for each in scene["buildings"] if each["number"] in preview["buildings"]]
    tiles = [at for building in falling for at in building["tiles"]]
    return [
        unit["name"]
        for unit in scene["units"]
        if unit["team"] == TEAM and not unit["is_dead"] and unit["at"] in tiles
    ]


def check_aim(
    state: Thing, choices: Thing, scene: Thing, preview: Thing | None, *, is_asked: bool = False
) -> None:
    """Check what the player sees who is about to throw a grenade.

    `preview` is what the library says about it, or nothing when it cannot be thrown there.
    """
    would = preview or {"tiles": [], "units": [], "buildings": []}
    check_frames(state["steps"], choices["throws"], scene, Look(TEAM_COLORS[TEAM], WIDE))
    frames = [piece for piece in state["blast"] if isinstance(piece["key"], list)]
    check_frames(frames, would["tiles"], scene, Look(YELLOW, NARROW))
    buildings = {each["number"]: each for each in scene["buildings"]}
    for number in would["buildings"]:
        bars = [piece for piece in state["blast"] if piece["key"] == number]
        check_bars(bars, buildings[number])
    is_all = len(state["blast"]) == len(frames) + BARS * len(would["buildings"])
    expect(is_all, "there are bars around a building that would not collapse")
    seen = {each["thing"]: each["odds"] for each in state["labels"] if each["odds"]}
    hurt = {f"units {unit}": "would be hurt" for unit in would["units"]}
    expect(seen == hurt, f"above the units is {seen}, and not {hurt}")
    names = {unit["id"]: unit["name"] for unit in scene["units"]}
    says = f"{names[choices['unit']]}, {choices['grenades'][0]['name']}: "
    if preview:
        who = [names[unit] for unit in would["units"]] or ["nobody that you can see"]
        says += f"It would hurt {listed(who)}."
        for number in would["buildings"]:
            says += f" {buildings[number]['name']} would be about to collapse."
    else:
        says += "Aim at a tile with a frame."
    expect(state["supplies"] == says, f"it says {state['supplies']!r}, and not {says!r}")
    check_buttons(state, choices, is_aiming=True, is_asked=is_asked)
    asks = ""
    if is_asked:
        check_question(state)
        asks = (
            f"{listed(ours_in_danger(scene, would))} would be in a building that is about to"
            " collapse. You have the rest of this turn to get them out. Throw the grenade?"
        )
    expect(state["news"] == asks, f"it asks {state['news']!r}, and not {asks!r}")
    check_texts(state)


def check_state(state: Thing, choices: Thing | None, scene: Thing) -> None:
    """Check that the player sees what the chosen unit can do. Without choices, that is nothing."""
    names = {unit["id"]: unit["name"] for unit in scene["units"]}
    can = choices or {"steps": [], "shots": []}
    walks = [step["to"] for step in can["steps"]]
    check_frames(state["steps"], walks, scene, Look(TEAM_COLORS[TEAM], WIDE))
    expect(not state["blast"], "it shows what a grenade would do, and nobody throws one")
    odds = {
        f"units {shot['target']}": f"{shot['chance']}% to hit, {shot['critical']}% critical, "
        + ("flanked" if shot["flanked"] else f"cover takes {shot['cover']}%")
        for shot in can["shots"]
    }
    seen = {each["thing"]: each["odds"] for each in state["labels"] if each["odds"]}
    expect(seen == odds, f"the odds are {seen}, and not {odds}")
    expect(not state["has_effect"], "the line of a shot or a flash stays")
    supplies = ""
    if choices:
        counted = [
            f"{number} {what}{'' if number == 1 else 's'} left"
            for number, what in ((choices["actions"], "action"), (choices["ammo"], "shot"))
        ]
        supplies = f"{names[choices['unit']]}: {', '.join(counted)}"
    expect(state["supplies"] == supplies, f"it says {state['supplies']!r}, and not {supplies!r}")
    check_buttons(state, choices)
    check_texts(state)


def compare(screen: Thing, scene: Thing, event: Thing, colors: Colors) -> None:
    """Raise `ScreenError` when the screen is not as in the scene that comes after an event."""
    on_screen: dict[Key, list[Thing]] = defaultdict(list)
    outlines: dict[Key, list[Thing]] = defaultdict(list)
    for piece in screen["pieces"]:
        where = outlines if piece["is_outline"] else on_screen
        where[key_of(piece["list"], piece["key"])].append(piece)
    labels: dict[Key, str] = {}
    health: dict[Key, list[int]] = {}
    for each in screen["labels"]:
        name, _, key = each["thing"].partition(" ")
        labels[key_of(name, json.loads(key))] = each["label"]
        health[key_of(name, json.loads(key))] = each["health"]
    check_effect(event, on_screen.pop(key_of("effects", 0), []), scene)
    check_signs(on_screen, scene, screen["highest_level"])
    tiles = {tuple(tile["at"]): tile for tile in scene["tiles"]}
    for unit in scene["units"]:
        key = key_of("cover", unit["id"])
        try:
            check_cover(unit, tiles[tuple(unit["at"])], on_screen.pop(key, []), outlines[key])
        except ScreenError as wrong:
            raise ScreenError(f"The cover of {unit}: {wrong}") from None
    for name, check in CHECKS.items():
        for thing in scene[name]:
            key = key_of(name, thing[KEYS[name]])
            pieces = on_screen.pop(key, [])
            expect(pieces or name == "buildings", f"{key} is missing: {thing}")
            try:
                check(thing, pieces, colors)
                if name in ("units", "markers") and not thing.get("is_dead"):
                    lines = lines_of(thing["team"], is_marker=name == "markers")
                    check_lines(pieces, outlines[key], lines)
            except ScreenError as wrong:
                raise ScreenError(
                    f"{key}: {wrong}. It should be {thing}, and is {pieces}"
                ) from None
            label = labels.pop(key, "").split("  ")
            says = label_of(name, thing)
            is_said = " ".join(label) == " ".join(says)
            expect(is_said, f"the text above {key} is {label}, and should be {says}")
            points = [thing.get("hp", 0), thing.get("full_hp", 0)] if says else None
            expect(health.get(key) == points, f"{key} has the health {health.get(key)}")
            if name != "buildings":
                is_shown = level_of(name, thing) <= screen["highest_level"]
                both = pieces + outlines[key]
                is_right = all(piece["shown"] == is_shown for piece in both)
                expect(is_right, f"{key} is hidden and should not be, or the other way around")
    expect(not labels, f"there is text above nothing: {labels}")
    expect(not on_screen, f"nobody knows what this is: {list(on_screen)[:3]}")


def check_colors(colors: Colors) -> None:
    for what, seen in colors.items():
        expect(len(seen) == 1, f"{what} has more than one color: {seen}")
    for (what, *rest), seen in colors.items():
        dark = colors.get((what, *rest[:-1], False))
        if what in ("tile", "obstacle") and rest[-1] and dark:
            now, then = (luminance(color_of(min(each))) for each in (seen, dark))
            expect(then < MOST_OUT_OF_VIEW * now, f"{rest[0]} is not darker out of view")
    for team, living in TEAM_COLORS.items():
        if dead := colors.get(("unit", team, True)):
            is_dim = luminance(color_of(min(dead))) < MOST_DEAD * luminance(color_of(living))
            expect(is_dim, f"the dead of the {team} are nearly as bright as the living")
