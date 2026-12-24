"""Make the setups of the same battles in both sim engines, and print what differs.

    uv run python tests/compare_maps.py --seeds 5000 --processes 3

A seed takes 0.02 to 0.1 seconds, and nearly all of that is Python. Seeds of every length in bytes
are always part of it, and so are some that both have to refuse.

The comparison counts what came up, and fails when something that matters never did. Everything
takes about 3,000 seeds. `--partly` asks for less, for a short run.
"""

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from typing import Any, NamedTuple, cast

from rust_engine import RustEngine, verdict
from seeds import WHERE_BYTES_END, seeds_for
from xpired import codec, terrain
from xpired.dice import MAX_SEED
from xpired.drawing import (
    BLOCKS,
    CREEK,
    CROPS,
    FORD,
    STAIRS,
    TERRAIN,
    WALLS,
    WATER,
    WAYS,
    turn,
)
from xpired.map_data import DIRECTIONS, LOW, MapData
from xpired.places.place import Place
from xpired.scenario import new_battle
from xpired.terrain import NEIGHBORS, TRIES
from xpired.themes import THEMES

SPECIAL = (
    *WHERE_BYTES_END,
    # The way to the enemy was too long in its first layout. That happens once in 10,000 seeds.
    9583,
)
REFUSED = (-1, MAX_SEED + 1, 2**512)

COMPASS = ("north", "east", "south", "west")

# The generator keeps the type of its unfinished maps to itself.
type Land = Any


class Before(NamedTuple):
    ground: str
    marks: str


class Result(NamedTuple):
    """Times are in seconds."""

    differences: list[str]
    came_up: Counter[str]
    python: float
    rust: float
    slowest: float


def difference(python: object, rust: object, where: str = "Setup") -> str | None:
    """Say where two setups differ first, or return None if they are the same."""
    if isinstance(python, dict) and isinstance(rust, dict):
        ours, theirs = cast("dict[str, object]", python), cast("dict[str, object]", rust)
        if list(ours) != list(theirs):
            return f"{where} has the fields {list(ours)} in Python and {list(theirs)} in Rust."
        found = (difference(ours[name], theirs[name], f"{where}, {name}") for name in ours)
        return next(filter(None, found), None)
    if isinstance(python, list) and isinstance(rust, list):
        left, right = cast("list[object]", python), cast("list[object]", rust)
        # Positions and tiles are short lists that say more as a whole.
        if not any(isinstance(item, list | dict) for item in (*left, *right)):
            return None if left == right else f"{where}: Python {left}, Rust {right}"
        pairs = enumerate(zip(left, right, strict=False))
        found = (difference(*pair, f"{where}[{number}]") for number, pair in pairs)
        size = f"{where} has {len(left)} items in Python and {len(right)} in Rust."
        return next(filter(None, found), None if len(left) == len(right) else size)
    return None if python == rust else f"{where}: Python {python!r}, Rust {rust!r}"


# What came up in this process. The names of what has to are in `OFTEN` and `SELDOM`.
CAME_UP: Counter[str] = Counter()


def count(what: str, *, when: bool = True) -> None:
    """Count something if `when` is true. `True` counts as 1, and `False` as 0."""
    CAME_UP[what] += when


def watch(name: str, after: Callable[[Land, Before, Any], None]) -> None:
    """Call `after` with the map, how it was before and the answer each time a step ends.

    A finished map does not tell how it came to be, such as which places did not fit. The steps of
    the generator know, but they should not have to count anything only for a test. So this puts
    another function in the place of a step while the program runs, which is called monkey patching.
    When the generator calls `_add_creek`, Python looks that name up in the module `terrain`, and
    finds `watched`.
    """
    step = cast("Callable[..., Any]", vars(terrain)[name])

    def watched(land: Land, *rest: object) -> object:
        before = _snapshot(land)
        answer = step(land, *rest)
        after(land, before, answer)
        return answer

    setattr(terrain, name, watched)


def _snapshot(land: Land) -> Before:
    """Put all rows of a map behind one another into one text.

    The generator goes on to change its lists, and a text stays as it is.
    """
    return Before(*("".join(map("".join, part)) for part in (land.ground, land.marks)))


def _changed(land: Land, before: Before) -> bool:
    """Say whether anything new stands on the map."""
    return before.marks != _snapshot(land).marks


def after_streets(land: Land, before: Before, _: object) -> None:
    flat = [street.right - street.left > street.bottom - street.top for street in land.streets]
    count("Two streets crossed", when=len(flat) > 1)
    count("The only street ran from left to right", when=flat == [True])
    count("The only street ran from top to bottom", when=flat == [False])
    count("A canal had footbridges", when=_changed(land, before))


def after_squads(land: Land, _: Before, __: object) -> None:
    soldiers = sorted(
        column for row in land.marks for column, mark in enumerate(row) if mark == "S"
    )
    # They stand 2 tiles apart, and a tile takes two columns.
    even = [soldiers[0] + 4 * number for number in range(len(soldiers))]
    count("Somebody had to start beside the water", when=soldiers != even)


def after_stream(land: Land, before: Before, there: object) -> None:
    count("There was a stream" if there else "There was no room for a stream")
    after = _snapshot(land).ground
    count("A stream had a ford", when=after.count(FORD) > before.ground.count(FORD))


def after_creek(_: Land, __: Before, there: object) -> None:
    count("There was a creek" if there else "There was no room for a creek")


def after_winding_way(land: Land, _: Before, way: list[tuple[int, int]]) -> None:
    count("Water ran under a street", when=any(map(land.on_street, way)))


def after_roads(land: Land, before: Before, _: object) -> None:
    after = _snapshot(land).ground
    crossed = {old for old, new in zip(before.ground, after, strict=True) if old != new}
    count("A road took the place of a ford", when=FORD in crossed)
    count("A road went over a creek", when=CREEK in crossed)
    count("A road went over water", when=WATER in crossed)
    count("A road wandered over the land", when=not land.streets)


def after_field(land: Land, before: Before, _: object) -> None:
    after = _snapshot(land).ground
    count("A field was planted" if after != before.ground else "There was no room for a field")
    count("A field had something around it", when=_changed(land, before))


def after_woods(land: Land, before: Before, _: object) -> None:
    count("Woods grew", when=_changed(land, before))


def after_parking(land: Land, before: Before, _: object) -> None:
    count("Something was parked", when=_changed(land, before))


def after_scatter(land: Land, before: Before, _: object) -> None:
    columns = 2 * land.width + 1
    new = zip(before.marks, _snapshot(land).marks, strict=True)
    # A snapshot is one long text. Divided by the length of a row, a place in it gives the row and
    # the column. Two of each make a tile.
    for place in (place for place, (old, mark) in enumerate(new) if old != mark):
        planted = land.ground[place // columns // 2][place % columns // 2] == CROPS
        count("Something stood in a field" if planted else "Something stood on open ground")


def after_pockets(land: Land, before: Before, _: object) -> None:
    count("A pocket was filled", when=_changed(land, before))


class Places:
    """Counts the places that did not fit, one after the other."""

    def __init__(self) -> None:
        self.missed = 0

    def after_spots(self, _: Land, __: Before, spots: list[object]) -> None:
        self.missed = 0 if spots else self.missed + 1
        count("A place did not fit", when=not spots)
        count("There was no room for one more place", when=self.missed == TRIES)

    def after_build(self, land: Land, _: Before, __: object) -> None:
        self.missed = 0
        site = land.sites[-1]
        count(_built(site.place))
        # The generator does not tell which way it turned a drawing, so this tries all of them.
        way = next(way for way in range(WAYS) if turn(site.place.rows, way) == site.rows)
        count(_faced(way, upstairs=bool(site.place.upper)))
        others = land.streets or [other.box for other in land.sites[:-1]]
        gaps = [cast("int", site.box.gap(other)) for other in others]
        if gaps:
            is_near = min(gaps) <= (1 if land.streets else NEIGHBORS)
            count("A place was near others" if is_near else "A place was far from others")


def _built(place: Place) -> str:
    # Two places can have the same name. Their first rows then say which is which.
    return f"{place.name} was built ({'/'.join(place.rows[:3]).replace(' ', '')})"


def _faced(way: int, *, upstairs: bool) -> str:
    return f"A place with {'several floors' if upstairs else 'one floor'} faced way {way}"


def watch_the_generator() -> None:
    places = Places()
    for name, after in (
        ("_add_streets", after_streets),
        ("_place_squads", after_squads),
        ("_add_stream", after_stream),
        ("_add_creek", after_creek),
        ("_winding_way", after_winding_way),
        ("_add_roads", after_roads),
        ("_add_field", after_field),
        ("_add_woods", after_woods),
        ("_park", after_parking),
        ("_scatter", after_scatter),
        ("_fill_pockets", after_pockets),
        ("_spots", places.after_spots),
        ("_build", places.after_build),
    ):
        watch(name, after)
    buildings, problem_with = vars(terrain)["_buildings"], terrain.problem_with

    def watched_buildings(land: Land, way: int) -> Iterable[object]:
        count(f"The map was turned way {way}")
        count(f"The theme was {land.theme.where!r}")
        return buildings(land, way)

    def watched_problem(found: terrain.Terrain) -> str | None:
        problem = problem_with(found)
        count(f"A layout was thrown away because {problem}", when=problem is not None)
        return problem

    for name, step in (("_buildings", watched_buildings), ("problem_with", watched_problem)):
        setattr(terrain, name, step)


def count_map(data: MapData) -> None:
    for kind in data.terrain:
        count(f"Ground: {kind.name}")
    for name in {obstacle.kind for obstacle in data.obstacles}:
        count(f"Obstacle: {name}")
    for name in SPECIAL_NAMES:
        count(f"A map was {name}", when=data.name.endswith(name))
    count("One thing stood on several tiles", when=any(len(o.tiles) > 1 for o in data.obstacles))
    for link in data.links:
        count(f"Way up from {'upstairs' if link.a.level else 'the ground'}: {link.kind}")
        count("A ladder was two storeys high", when=link.b.level - link.a.level > 1)
    for structure in data.structures:
        count("A building can collapse" if structure.needs else "A building never collapses")
    for door in data.obstacles:
        if door.edge and door.swings_into:
            stays = door.swings_into[:2] == door.edge[:2]
            side = (("west", "east"), ("north", "south"))[door.edge.axis][stays]
            count(f"A door swung to the {side}")
    slopes = {(tile.position, tile.up): tile for tile in data.tiles if tile.rise}
    for (at, up), tile in slopes.items():
        if tile.terrain == STAIRS:
            count(f"Stairs went up to the {COMPASS[up]}")
            continue
        count(f"A slope went up to the {COMPASS[up]}")
        dx, dy = DIRECTIONS[up]
        ahead = at._replace(x=at.x + dx, y=at.y + dy)
        count("A slope was several tiles long", when=(ahead, up) in slopes)
        count("A slope led out of a ditch", when=tile.height == -LOW)


# Only maps with at least two woods are named after them, and some themes never have that many.
SPECIAL_NAMES = sorted(
    {theme.by_stream for theme in THEMES if theme.by_stream}
    | {theme.by_creek for theme in THEMES if theme.by_creek}
    | {theme.in_woods for theme in THEMES if theme.in_woods and theme.woods[1] > 1}
)

# What has to come up in every run.
OFTEN = (
    *(f"The theme was {theme.where!r}" for theme in THEMES),
    *(f"The map was turned way {way}" for way in range(WAYS)),
    "Two streets crossed",
    "The only street ran from left to right",
    "The only street ran from top to bottom",
    "A canal had footbridges",
    "There was a stream",
    "A stream had a ford",
    "There was a creek",
    "A road went over a creek",
    "A road wandered over the land",
    "A field was planted",
    "There was no room for a field",
    "A field had something around it",
    "Woods grew",
    "Something was parked",
    "Something stood in a field",
    "Something stood on open ground",
    "A pocket was filled",
    "A place did not fit",
    "A place was near others",
    "A place was far from others",
    "One thing stood on several tiles",
    "Way up from the ground: ladder",
    "Way up from the ground: stairs",
    *(f"Stairs went up to the {side}" for side in COMPASS),
    *(f"A door swung to the {side}" for side in COMPASS),
    "A building can collapse",
    "A building never collapses",
    # One of the special seeds has it. When that is no longer so, look for another.
    "A layout was thrown away because the way to the enemy is too long",
)
# What takes more seeds than a short run has.
SELDOM = (
    *(f"A map was {name}" for name in SPECIAL_NAMES),
    *sorted({_built(place) for theme in THEMES for place in (*theme.main, *theme.others)}),
    *(_faced(way, upstairs=upstairs) for upstairs in (False, True) for way in range(WAYS)),
    *(f"Ground: {kind.name}" for kind in TERRAIN.values()),
    *sorted({f"Obstacle: {kind.name}" for kind in (*WALLS.values(), *BLOCKS.values())}),
    "Obstacle: parapet",
    "Somebody had to start beside the water",
    "There was no room for a stream",
    "There was no room for a creek",
    "Water ran under a street",
    "A road took the place of a ford",
    "A road went over water",
    "There was no room for one more place",
    *(f"A slope went up to the {side}" for side in COMPASS),
    "A slope was several tiles long",
    "A slope led out of a ditch",
    "Way up from upstairs: ladder",
    "Way up from upstairs: stairs",
    "A ladder was two storeys high",
    # The other two reasons cannot happen, because every layout has room for both squads at opposite
    # ends. `engine/tests/generator.rs` checks them.
    "A layout was thrown away because part of the map cannot be reached",
    "A layout was thrown away because there is no cover along the way",
)


def compare_seeds(seeds: list[int]) -> Result:
    # This is a process of its own, so nothing has to undo it.
    watch_the_generator()
    rust = RustEngine()
    differences: list[str] = []
    python_time = rust_time = slowest = 0.0
    for seed in seeds:
        start = time.perf_counter()
        setup = new_battle(seed)
        middle = time.perf_counter()
        found = rust.ask({"ask": "new_battle", "seed": str(seed)})
        took = time.perf_counter() - middle
        python_time += middle - start
        rust_time += took
        slowest = max(slowest, took)
        count_map(setup.map)
        expected = json.dumps(codec.encode(setup), separators=(",", ":"), ensure_ascii=False)
        if found != expected:
            what = difference(json.loads(expected), json.loads(found))
            differences.append(f"Seed {seed}: {what or 'Only the text differs.':.1000}")
    return Result(differences, CAME_UP, python_time, rust_time, slowest)


def compare_refused() -> list[str]:
    """List the seeds that are out of range and yet not refused by both sim engines."""
    rust = RustEngine()
    wrong: list[str] = []
    for seed in REFUSED:
        try:
            new_battle(seed)
        except ValueError:
            answer = json.loads(rust.ask({"ask": "new_battle", "seed": str(seed)}))
            if list(answer) != ["error"]:
                wrong.append(f"Seed {seed}: Only Python refuses it.")
        else:
            wrong.append(f"Seed {seed}: Python does not refuse it.")
    return wrong


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=int, help="the first seed, or the whole range if left out")
    parser.add_argument("--seeds", type=int, default=100, help="how many seeds to compare")
    parser.add_argument("--processes", type=int, default=1, help="how many to split them over")
    parser.add_argument("--partly", action="store_true", help="need only what comes up often")
    options = parser.parse_args()
    seeds = [*SPECIAL, *seeds_for(options.seeds, options.first)]
    differences = compare_refused()
    parts = [seeds[number :: options.processes] for number in range(options.processes)]
    with ProcessPoolExecutor(options.processes) as pool:
        results = list(pool.map(compare_seeds, parts))
    came_up: Counter[str] = Counter()
    for result in results:
        came_up.update(result.came_up)
        differences += result.differences
    for found in differences:
        print(found)
    needed = OFTEN if options.partly else (*OFTEN, *SELDOM)
    for what in needed:
        print(f"{what}: {came_up[what]}")
    python, rust = (sum(times) / len(seeds) * 1000 for times in _times(results))
    slowest = max(result.slowest for result in results) * 1000
    print(f"Milliseconds for a battle: Python {python:.0f}, Rust {rust:.1f}, at most {slowest:.1f}")
    missing = [what for what in needed if not came_up[what]]
    if missing:
        print("This compared too little, because these never came up:", *missing, sep="\n  ")
    print(verdict(len(differences)))
    sys.exit(bool(differences or missing))


def _times(results: list[Result]) -> tuple[list[float], list[float]]:
    return [result.python for result in results], [result.rust for result in results]


if __name__ == "__main__":
    main()
