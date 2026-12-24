"""Ask both sim engines the same questions about maps and dice, and print where they disagree.

    uv run python tests/compare_engines.py --first 0 --seeds 1000 --rough 1000 --strip

A seed takes about 10 seconds, so run a few parts with different first seeds at the same time.
`--every 9` asks about every ninth tile only, and `--speed` measures both sim engines instead.

A seed stands for a generated map, the same map with hills or more floors, and all of them again
after doors were used, obstacles were destroyed and a building fell. The rough maps are small and
random. The comparison fails when something that matters never came up.

That both agree is no proof that they are right. So `slow_sight.py`, which only follows the written
rules, judges what they say about sight from one or two tiles of each map, apart from the strip.

The written rules in docs/rules.md decide which sim engine is wrong. Each disagreement is saved in
engine/target/disagreements. Once "expected" has the right answer in it, the file can move to
engine/tests/saved, where `cargo test` asks the same questions again.
"""

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from hashlib import sha256
from typing import Any

from hypothesis import HealthCheck, Phase, given, settings
from hypothesis import strategies as st

from helpers import wall, with_tiles
from landscapes import with_floors, with_hills
from rough_maps import rough_maps
from rust_engine import ENGINE, DisagreementError, RustEngine, only_in, save, text, verdict
from seeds import seeds_for
from slow_sight import CASES, Witness
from xpired import codec
from xpired.battle_map import BattleMap
from xpired.dice import MAX_SEED, Dice, Purpose, seed_to_text
from xpired.map_data import (
    DIRECTIONS,
    LOW,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    MapData,
    Position,
    Structure,
    Tile,
    distance_squared,
    edge_beside,
)
from xpired.rules import RULES, Rules, check_rules
from xpired.terrain import generate

SIGHT = 11
MAPS_IN_STRIP = 10


class Judge:
    """One map in both sim engines, and the comparison of what they say about it.

    `self.map` is the one in Python. The program in Rust has its own, and whoever changes one here
    changes the other too.
    """

    def __init__(self, rust: RustEngine, name: str, data: MapData, rules: Rules = RULES) -> None:
        self.name = name
        self.map = BattleMap(data, rules)
        self._rust = rust
        # The questions that changed the map. They go into a saved disagreement, because its last
        # question makes sense only on the map as it was then.
        self._so_far: list[dict[str, Any]] = []
        self._change("load", answer=True, map=codec.encode(data), rules=codec.encode(rules))

    def compare(
        self,
        ask: str,
        expected: object,
        by: str = "Python",
        **details: Any,  # noqa: ANN401  Each question has other details
    ) -> None:
        question = {"ask": ask, **details}
        found = self._rust.ask(question)
        if found == text(expected):
            return
        python, rust = json.loads(text(expected)), json.loads(found)
        file = save(self.name.split(",")[0], [*self._so_far, question], python, rust)
        details.pop("map", None)
        raise DisagreementError(
            f"{self.name}: Rust disagrees with {by}.\n  Question: {ask} {text(details):.2000}\n"
            f"  Only {by}: {text(only_in(python, rust)):.2000}\n"
            f"  Only Rust: {text(only_in(rust, python)):.2000}\n  Saved in {file}"
        )

    def _change(self, ask: str, *, answer: bool, **details: Any) -> None:  # noqa: ANN401  Same here
        self.compare(ask, answer, **details)
        self._so_far.append({"ask": ask, **details})

    def destroy(self, obstacle: int) -> None:
        self.map.damage(obstacle, self.map.obstacle_hp[obstacle])
        self._change("destroy", answer=True, obstacle=obstacle)
        COVERED["An obstacle was destroyed"] += 1

    def use_door(self, door: int) -> None:
        is_open = self.map.use_door(door)
        self._change("use_door", answer=is_open, door=door)
        COVERED["A door was opened" if is_open else "A door was closed"] += 1

    def collapse(self, building: int) -> None:
        rubble = self.map.collapse(building)
        self._change("collapse", answer=True, building=building)
        COVERED["A building fell"] += 1
        COVERED["A building left rubble"] += bool(rubble)

    def ask_everything(self, dice: Dice, every: int = 1, radius: int = SIGHT) -> None:
        paths, sight = self.map.paths, self.map.sight
        self._count_floors()
        everywhere = sorted(self.map.tiles)
        starts = [tile for tile in everywhere if self.map.standable(tile)]
        # Stairs and ladders are rare, so both of their ends are always asked about.
        ends = {end for link in self.map.links for end in (link.a, link.b)}
        starts = [at for number, at in enumerate(starts) if number % every == 0 or at in ends]

        def pick(tiles: list[Position]) -> Position:
            return tiles[dice.roll(0, len(tiles) - 1)]

        pairs: list[tuple[Position, Position]] = []
        for start in starts:
            neighbors = paths.neighbors(start)
            self.compare("neighbors", neighbors, tile=start)
            self._count_steps(start, [tile for tile, _ in neighbors])
            self.compare("reach", _stops(paths.reach(start)), start=start, budget=None, avoid=[])
            budget, avoid = dice.roll(0, 24), [pick(everywhere) for _ in range(8)]
            some = _stops(paths.reach(start, budget, frozenset(avoid)))
            self.compare("reach", some, start=start, budget=budget, avoid=avoid)
            seen = sorted(sight.visible_from(start, radius))
            self.compare("visible_from", seen, tile=start, radius=radius)
            pairs += [(start, pick(everywhere)), (pick(everywhere), start), (start, pick(seen))]
            pairs += [(start, start._replace(x=start.x + dice.roll(-6, 6))) for _ in range(2)]
        lines = [sight.sight_lines(*pair) for pair in pairs]
        self.compare("sight_lines", lines, pairs=pairs)
        for pair, found in zip(pairs, lines, strict=True):
            COVERED["Two people had several clear lines"] += len(found) > 1
            self._count_leaning(pair, next(iter(found), None))

    def judge_sight(self, starts: list[Position], radius: int) -> None:
        """Compare Rust with Python, and then with the third program for sight, `slow_sight.py`.

        Python comes first. If Rust agrees with it and not with the third one, both sim engines are
        wrong, or the third one is.
        """
        sight, witness = self.map.sight, Witness(self.map)
        for start in starts:
            near = [at for at in sorted(self.map.tiles) if _is_near(start, at, radius)]
            pairs = [(start, at) for at in near]
            lines = [witness.lines(*pair) for pair in pairs]
            for by, found in (
                ("Python", [sight.sight_lines(*pair) for pair in pairs]),
                ("the written rules", lines),
            ):
                self.compare("sight_lines", found, by, pairs=pairs)
            seen = [at for at, found in zip(near, lines, strict=True) if found]
            for by, view in (
                ("Python", sorted(sight.visible_from(start, radius))),
                ("the written rules", seen),
            ):
                self.compare("visible_from", view, by, tile=start, radius=radius)
            for arc in (False, True):
                python = [
                    sight.shattered_by(*pair, in_an_arc=arc)
                    if (sight.clear_arc(*pair) if arc else sight.clear_line(*pair))
                    else None
                    for pair in pairs
                ]
                rules = [
                    witness.shattered(*pair, arc=arc) if witness.clear(*pair, arc=arc) else None
                    for pair in pairs
                ]
                self.compare("flights", python, pairs=pairs, arc=arc)
                self.compare("flights", rules, "the written rules", pairs=pairs, arc=arc)
        for case, times in witness.cases.items():
            COVERED[case] += times

    def _count_floors(self) -> None:
        grid = self.map
        above = range(2, grid.levels)
        COVERED["A map had floors on level 2"] += grid.levels > 2
        COVERED["A map had floors on level 3 or higher"] += grid.levels > 3
        for edge in grid.barriers:
            beside = Position(edge.x, edge.y, edge.level)
            before = beside._replace(
                x=edge.x - (edge.axis == WEST_EDGE), y=edge.y - (edge.axis == NORTH_EDGE)
            )
            if beside not in grid.tiles and before not in grid.tiles:
                COVERED["A wall stood beside a hole"] += 1
                COVERED["A wall stood beside a hole on level 2 or higher"] += edge.level in above

    def _count_steps(self, start: Position, neighbors: list[Position]) -> None:
        grid = self.map
        COVERED["Somebody stood on a slope"] += grid.tiles[start].rise > 0
        COVERED["Somebody stood on level 1"] += start.level == 1
        COVERED["Somebody stood on level 2 or higher"] += start.level > 1
        for link in grid.links:
            if start in (link.a, link.b):
                is_stairs = any(grid.tiles[end].rise for end in (link.a, link.b))
                COVERED["Stairs led to a floor" if is_stairs else "A ladder was a step"] += 1
        for tile in neighbors:
            dx, dy = tile.x - start.x, tile.y - start.y
            if tile.level == start.level and abs(dx) + abs(dy) == 1:
                edge = edge_beside(start, dx, dy)
                barrier = grid.barriers.get(edge)
                owners = barrier.owners if barrier else ()
                kinds = {grid.obstacles[owner].kind for owner in owners}
                COVERED["A step went over an obstacle"] += bool(kinds)
                COVERED["A step went over rubble"] += "rubble" in kinds
                COVERED["A step went up or down a ledge"] += edge in grid.steps
        for way in DIRECTIONS:
            tile = start._replace(x=start.x + way[0], y=start.y + way[1])
            edge = edge_beside(start, *way)
            if not grid.standable(tile) or edge not in grid.steps:
                continue
            barrier = grid.barriers.get(edge)
            COVERED["A low wall on a ledge was too high"] += bool(barrier and barrier.crossable)
            covers = [grid.edge_height(edge_beside(start, *side)) for side in _sides_of(way)]
            COVERED["A ledge kept somebody from leaning"] += (
                not barrier and max(covers) >= self.map.rules.lean_height
            )

    def _count_leaning(
        self, pair: tuple[Position, Position], line: tuple[Position, Position] | None
    ) -> None:
        COVERED["A line was clear" if line else "A line was blocked"] += 1
        for unit, end in zip(pair, line or pair, strict=True):
            way = (end.x - unit.x, end.y - unit.y)
            if way != (0, 0):
                # Two sides can have high cover. The first one is what the unit leans around.
                cover = next(
                    side
                    for side in _sides_of(way)
                    if self.map.edge_height(edge_beside(unit, *side)) >= self.map.rules.lean_height
                )
                COVERED[_leaning(cover, way)] += 1


def _is_near(a: Position, b: Position, radius: int) -> bool:
    return distance_squared(a, b) <= radius * radius


def _sides_of(way: tuple[int, int]) -> list[tuple[int, int]]:
    """List the directions to the left and right of another one, in the usual order.

    Two directions are at a right angle when x times x plus y times y is 0.
    """
    return [side for side in DIRECTIONS if side[0] * way[0] + side[1] * way[1] == 0]


def _leaning(cover: tuple[int, int], way: tuple[int, int]) -> str:
    names = dict(zip(DIRECTIONS, ("north", "east", "south", "west"), strict=True))
    return f"Somebody leaned {names[way]} around cover to the {names[cover]}"


# How often each of these came up. A comparison proves nothing about what never did, so this program
# fails when one of them stays at 0.
COVERED = dict.fromkeys(
    (
        "A door was opened",
        "A door was closed",
        "An obstacle was destroyed",
        "A building fell",
        "A building left rubble",
        "Somebody stood on a slope",
        "Somebody stood on level 1",
        "Somebody stood on level 2 or higher",
        "A map had floors on level 2",
        "A map had floors on level 3 or higher",
        "A wall stood beside a hole",
        "A wall stood beside a hole on level 2 or higher",
        "A ladder was a step",
        "Stairs led to a floor",
        "A step went over an obstacle",
        "A step went over rubble",
        "A step went up or down a ledge",
        "A low wall on a ledge was too high",
        "A ledge kept somebody from leaning",
        "A line was clear",
        "A line was blocked",
        "Two people had several clear lines",
        *(_leaning(cover, way) for cover in DIRECTIONS for way in _sides_of(cover)),
        "A wall on the ground level without any ground was destroyed",
        *CASES,
    ),
    0,
)


def _stops(
    reach: dict[Position, tuple[int, Position | None]],
) -> list[tuple[Position, int, Position | None]]:
    return [(tile, *reach[tile]) for tile in sorted(reach)]


def compare_seed(rust: RustEngine, seed: int, every: int) -> None:
    dice = Dice(seed, "map")
    flat = generate(seed).map
    judge = Judge(rust, f"Seed {seed}", flat)
    _compare_battle(judge, dice, every)
    higher, more = with_hills(flat, seed), with_floors(flat, 2, seed)
    changed = (
        ("hills and terraces", with_terraces(higher)),
        ("floors", more),
        ("both", with_hills(more, seed)),
    )
    # Each of these takes as long as the map itself, so every seed gets one of them. It also gets
    # rules of its own, because a sim engine that ignores the saved ones would pass otherwise.
    name, data = changed[seed % len(changed)]
    judge = Judge(rust, f"Seed {seed} with {name}", data, other_rules(dice))
    _compare_battle(judge, dice, every)


def compare_dice(rust: RustEngine) -> None:
    # The widest roll has room for every number of 32 bits, so it shows all bits of what the dice
    # gave. The others have 1 to 14,801 possible results, and start below, at and above 0.
    widest = (-(2**31), 2**31 - 1)
    limits = [widest] * 20 + [(low, low + 37 * low * low) for low in range(-20, 20)]
    purposes: tuple[Purpose, ...] = ("map", "battle")
    for number in range(300):
        seed = int.from_bytes(sha256(str(number).encode()).digest())
        for purpose in purposes:
            dice = Dice(seed, purpose)
            expected = [dice.roll(*each) for each in limits]
            question = {
                "ask": "rolls",
                "seed": seed_to_text(seed),
                "purpose": purpose,
                "limits": limits,
            }
            found = rust.ask(question)
            if found != text(expected):
                file = save(f"Dice {number}", [question], expected, json.loads(found))
                raise DisagreementError(
                    f"The engines disagree about the dice of seed {seed} for the "
                    f"{purpose}.\n  Saved in {file}"
                )


def other_rules(dice: Dice) -> Rules:
    """Change every number that movement, sight and throws read."""
    easy_step = dice.roll(0, 3)
    rules = replace(
        RULES,
        step_cost=dice.roll(1, 4),
        diagonal_cost=dice.roll(1, 6),
        vault_cost=dice.roll(1, 6),
        easy_step=easy_step,
        highest_step=max(1, easy_step + dice.roll(0, 4)),
        eye_height=dice.roll(3, 9),
        lean_height=dice.roll(3, 9),
        glass_height=dice.roll(3, 12),
        throw_height=dice.roll(12, 30),
        rubble_height=dice.roll(1, 9),
    )
    check_rules(rules)
    return rules


def with_terraces(data: MapData) -> MapData:
    """Make ledges that people can climb, with a low wall on some of them, which is too high.

    The ground is 4 higher in every other strip of 6 columns. Every third ledge gets a wall.
    """
    raised = with_tiles(data, lambda tile: tile._replace(height=tile.height + tile.x // 6 % 2 * 4))
    first = max(obstacle.id for obstacle in data.obstacles) + 1
    ledges = sorted(BattleMap(raised).steps)[::3]
    fences = (wall(number, edge, LOW) for number, edge in enumerate(ledges, first))
    return replace(raised, obstacles=(*data.obstacles, *fences))


def _compare_battle(judge: Judge, dice: Dice, every: int) -> None:
    name, grid = judge.name, judge.map
    _ask_and_judge(judge, dice, every)
    doors = [each.id for each in grid.obstacles.values() if each.starts_open is not None]
    for door in doors:
        if dice.roll(0, 1):
            judge.use_door(door)
    judge.name = f"{name}, after doors were used"
    _ask_and_judge(judge, dice, every)
    for door in sorted(grid.open_doors):
        if dice.roll(0, 1):
            judge.use_door(door)
    for obstacle in list(grid.obstacles.values()):
        if obstacle.toughness != UNBREAKABLE and dice.roll(1, 5) == 1:
            judge.destroy(obstacle.id)
    judge.name = f"{name}, after doors were closed and obstacles were destroyed"
    _ask_and_judge(judge, dice, every)
    if grid.structures:
        judge.collapse(list(grid.structures)[dice.roll(0, len(grid.structures) - 1)])
        judge.name = f"{name}, after a building fell"
        _ask_and_judge(judge, dice, every)


def _ask_and_judge(judge: Judge, dice: Dice, every: int) -> None:
    judge.ask_everything(dice, every)
    people = [tile for tile in sorted(judge.map.tiles) if judge.map.standable(tile)]
    judge.judge_sight([people[dice.roll(0, len(people) - 1)]], SIGHT)


def compare_rough_maps(rust: RustEngine, count: int) -> None:

    # How Hypothesis makes up maps (see rough_maps.py). `derandomize` gives the same ones in every
    # run, so that anybody can repeat a failure. Without a `database`, it does not start with what
    # failed on this computer before. The phases are to make up maps, and to make one smaller after
    # it failed. Every smaller one that fails too is saved in the same file, and the smallest one
    # comes last.
    @settings(
        max_examples=count,
        deadline=None,
        database=None,
        derandomize=True,
        phases=(Phase.generate, Phase.shrink),
        suppress_health_check=[HealthCheck.too_slow],
    )
    @given(rough_maps(), st.integers(0, MAX_SEED))
    def compare(data: MapData, seed: int) -> None:
        dice = Dice(seed, "map")
        judge = Judge(rust, "Rough map", data, other_rules(dice) if dice.roll(0, 1) else RULES)
        grid = judge.map
        _compare_rough_map(judge, dice)
        for obstacle in list(grid.obstacles.values()):
            if obstacle.starts_open is not None:
                judge.use_door(obstacle.id)
        # Both sim engines get it wrong when a wall on the ground level without any ground is
        # destroyed. See "Where both sim engines are wrong" in docs/rules.md. So these walls come
        # last, and `slow_sight.py` is not asked after that.
        unlucky = [
            obstacle.id
            for obstacle in grid.obstacles.values()
            if obstacle.edge and obstacle.edge.level == 0 and not _has_ground(judge, obstacle.edge)
        ]
        for obstacle in list(grid.obstacles)[::2]:
            if obstacle not in unlucky:
                judge.destroy(obstacle)
        _compare_rough_map(judge, dice)
        for obstacle in unlucky:
            judge.destroy(obstacle)
            COVERED["A wall on the ground level without any ground was destroyed"] += 1
        if unlucky:
            judge.ask_everything(dice, radius=5)

    compare()


def _compare_rough_map(judge: Judge, dice: Dice) -> None:
    judge.ask_everything(dice, radius=5)
    tiles = sorted(judge.map.tiles)
    ends = [link.a for link in judge.map.links[:1]]
    judge.judge_sight([*ends, tiles[dice.roll(0, len(tiles) - 1)]], radius=5)


def _has_ground(judge: Judge, edge: Edge) -> bool:
    x, y, level, axis = edge
    before = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
    return not judge.map.tiles.keys().isdisjoint({Position(x, y, level), before})


def strip(seed: int = 1, count: int = MAPS_IN_STRIP) -> MapData:
    """Join maps from west to east along a bending river, so that the whole is no rectangle."""
    parts = [generate(seed + number).map for number in range(count)]
    # How many tiles south each map is moved. The river runs north, south and north again.
    bends = [abs((number * 7) % 48 - 24) for number in range(count)]
    joined: list[MapData] = []
    x = first_id = first_link = 0
    for part, y in zip(parts, bends, strict=True):
        joined.append(_moved(part, x, y, first_id, first_link))
        x += part.width
        first_id += max((obstacle.id for obstacle in part.obstacles), default=0) + 1
        first_link += len(part.links)
    terrain = {kind.letter: kind for part in parts for kind in part.terrain}
    return MapData(
        name="River",
        width=x,
        height=max(part.height + y for part, y in zip(parts, bends, strict=True)),
        terrain=tuple(terrain.values()),
        tiles=tuple(tile for part in joined for tile in part.tiles),
        obstacles=tuple(obstacle for part in joined for obstacle in part.obstacles),
        links=tuple(link for part in joined for link in part.links),
        structures=tuple(structure for part in joined for structure in part.structures),
    )


def _moved(data: MapData, dx: int, dy: int, first_id: int, first_link: int) -> MapData:
    """Move a map, and give its obstacles and links the next free numbers.

    Every map starts to count them from the beginning, so two of them would have the same ones.
    """

    def move[T: (Position, Edge, Tile)](at: T) -> T:
        return at._replace(x=at.x + dx, y=at.y + dy)

    def move_structure(structure: Structure) -> Structure:
        return replace(
            structure,
            tiles=tuple(map(move, structure.tiles)),
            obstacles=tuple(each + first_id for each in structure.obstacles),
            links=tuple(each + first_link for each in structure.links),
            supports=tuple(each + first_id for each in structure.supports),
        )

    return replace(
        data,
        tiles=tuple(map(move, data.tiles)),
        obstacles=tuple(
            replace(
                obstacle,
                id=obstacle.id + first_id,
                swings_into=obstacle.swings_into and move(obstacle.swings_into),
                tiles=tuple(map(move, obstacle.tiles)),
                edge=obstacle.edge and move(obstacle.edge),
            )
            for obstacle in data.obstacles
        ),
        links=tuple(replace(link, a=move(link.a), b=move(link.b)) for link in data.links),
        structures=tuple(map(move_structure, data.structures)),
    )


def compare_strip(rust: RustEngine) -> None:
    judge = Judge(rust, "Strip", strip())
    judge.ask_everything(Dice(1, "map"), every=60)
    judge.collapse(0)
    judge.ask_everything(Dice(2, "map"), every=60)


def measure_speed() -> None:
    one = generate(1).map
    _measure_map("One map", one)
    _measure_map("Hills and floors", with_hills(with_floors(one)))
    _measure_map("Strip", strip())


def _measure_map(name: str, data: MapData) -> None:
    print(f"{name}: {len(data.tiles)} tiles in {data.width} by {data.height}")
    question = text({"map": codec.encode(data), "rules": codec.encode(RULES)})
    speed = ["cargo", "run", "--quiet", "--release", "--locked", "--example", "speed"]
    rust = subprocess.run(  # noqa: S603  Nothing here comes from outside
        speed, cwd=ENGINE, input=question, capture_output=True, check=True, encoding="utf-8"
    )
    print("  Rust\n    " + rust.stdout.strip().replace("\n", "\n    ") + "\n  Python")
    grid = _measure(
        "Load the map", lambda: BattleMap(codec.decode(MapData, json.loads(question)["map"]))
    )
    tiles = [tile for tile in grid.tiles if grid.standable(tile)]
    _measure("Reach from every tile", lambda: [grid.paths.reach(tile) for tile in tiles])
    view = grid.sight.visible_from
    _measure("View from every tile", lambda: [view(tile, SIGHT) for tile in tiles])


def _measure[T](name: str, work: Callable[[], T]) -> T:
    """Print how long the first time takes. After that, Python remembers a lot."""
    start = time.perf_counter()
    result = work()
    print(f"    {name}: {(time.perf_counter() - start) * 1_000_000:.0f} microseconds")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=int, help="the first seed, or the whole range if left out")
    parser.add_argument("--seeds", type=int, default=0, help="how many seeds to compare")
    parser.add_argument("--every", type=int, default=1, help="ask about every so many tiles")
    parser.add_argument(
        "--rough", type=int, default=0, help="how many small random maps to compare"
    )
    parser.add_argument("--strip", action="store_true", help="compare a map ten times as large")
    parser.add_argument("--speed", action="store_true", help="measure both engines")
    options = parser.parse_args()
    if options.speed:
        measure_speed()
        return
    rust = RustEngine()
    failed = 0
    for seed in seeds_for(options.seeds, options.first):
        try:
            compare_seed(rust, seed, options.every)
        except DisagreementError as error:
            print(error, flush=True)
            failed += 1
    try:
        compare_dice(rust)
        if options.rough:
            compare_rough_maps(rust, options.rough)
        if options.strip:
            compare_strip(rust)
    except DisagreementError as error:
        print(error, flush=True)
        failed += 1
    for what, times in COVERED.items():
        print(f"{what}: {times}")
    missing = [what for what, times in COVERED.items() if not times]
    if missing:
        print("This compared too little, because some of these never came up.")
    print(verdict(failed))
    sys.exit(failed > 0 or bool(missing))


if __name__ == "__main__":
    main()
