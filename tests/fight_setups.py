"""Setups for battles that compare engines: changed generated ones, small random ones, bad ones."""

from collections.abc import Iterator, Sequence
from dataclasses import fields, replace
from itertools import count, product

from compare_engines import with_terraces
from fight_orders import chance, pick, shuffled
from helpers import field, ground, unit, with_tiles
from landscapes import with_floors, with_hills
from xpired.battle_map import BattleMap
from xpired.dice import Dice
from xpired.drawing import (
    BLOCKS,
    GRASS,
    INDOORS,
    MUD,
    ROOF,
    STEEP_ROOF,
    TERRAIN,
    WALLS,
    WATER,
    Kind,
)
from xpired.events import FORMAT, SIDES, BattleStarted, Grenade, Side, UnitSetup, Weapon
from xpired.map_data import (
    DIRECTIONS,
    LOW,
    NORTH_EDGE,
    STOREY,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
    Structure,
    Tile,
    edge_beside,
)
from xpired.rules import RULES, Rules, check_rules
from xpired.scenario import new_battle
from xpired.weapons import AUTOCANNON, FRAG, RIFLE, SHARD_GUN, SHOTGUN, SNIPER_RIFLE

# In a small random battle, both sides together.
MOST_UNITS = 8

_GROUNDS = (GRASS, INDOORS, MUD, WATER, ROOF, STEEP_ROOF)
_WEAPONS = (AUTOCANNON, RIFLE, SHARD_GUN, SHOTGUN, SNIPER_RIFLE)


# Numbers that differ from the usual ones


def any_rules(dice: Dice) -> Rules:
    """Change every number, because an engine that ignores the saved ones would pass otherwise."""
    lowest, low_cover = dice.roll(0, 20), dice.roll(1, 30)
    easy_step, eye_height = dice.roll(0, 3), dice.roll(3, 9)
    rules = Rules(
        version=dice.roll(1, 9),
        actions_per_turn=dice.roll(1, 4),
        close_range=dice.roll(0, 8),
        height_bonus=dice.roll(0, 40),
        bonus_height=dice.roll(1, 12),
        reaction_percent=dice.roll(20, 100),
        lowest_chance=lowest,
        highest_chance=dice.roll(60, 100),
        flank_critical_bonus=dice.roll(0, 90),
        critical_damage=dice.roll(0, 4),
        low_cover=low_cover,
        high_cover=low_cover + dice.roll(0, 40),
        cliff_height=max(1, easy_step + dice.roll(0, 8)),
        step_cost=dice.roll(1, 4),
        diagonal_cost=dice.roll(1, 6),
        vault_cost=dice.roll(1, 6),
        easy_step=easy_step,
        highest_step=max(1, easy_step + dice.roll(0, 4)),
        eye_height=eye_height,
        lean_height=dice.roll(3, 9),
        glass_height=dice.roll(3, 11),
        throw_height=eye_height + dice.roll(0, 24),
        blast_height=dice.roll(1, 12),
        fall_damage=dice.roll(0, 4),
        fall_height=dice.roll(1, 10),
        collapse_damage=dice.roll(0, 4),
        rubble_height=dice.roll(1, 9),
        rubble_hp=dice.roll(1, 9),
        rubble_toughness=dice.roll(0, UNBREAKABLE),
    )
    check_rules(rules)
    return rules


def any_weapon(dice: Dice) -> Weapon:
    if chance(dice, 30):
        return pick(dice, _WEAPONS)
    damage = dice.roll(1, 4)
    return Weapon(
        name=pick(dice, ("Bow", "Žaibas", "Mk. 2")),
        aim=dice.roll(-20, 20),
        near=dice.roll(-6, 12),
        far=dice.roll(0, 12),
        damage_low=damage,
        damage_high=damage + dice.roll(0, 4),
        critical=pick(dice, (0, 10, 50, 100)),
        # Without any ammunition, a weapon is of no use and cannot be loaded either.
        clip=dice.roll(0, 4),
        # Sometimes this is more than a unit ever has.
        actions=pick(dice, (1, 1, 1, 2, 2, 3)),
        reach=pick(dice, (0, 0, 6, 12, 20)),
        cover_damage=dice.roll(1, 9),
        tears=chance(dice, 35),
    )


def any_grenade(dice: Dice) -> Grenade:
    if chance(dice, 30):
        return FRAG
    return Grenade(
        name="charge",
        reach=dice.roll(2, 10),
        blast=dice.roll(0, 10),
        damage=dice.roll(1, 5),
        wall_blast=dice.roll(0, 6),
        wall_damage=pick(dice, (1, 3, 8, 20)),
    )


def _with_other_numbers(dice: Dice, setup: UnitSetup) -> UnitSetup:
    return replace(
        setup,
        name=pick(dice, (setup.name, f"Zoë {setup.id}")),
        hp=pick(dice, (1, 2, 4, 7, 12, 40)),
        aim=pick(dice, (10, 50, 70, 90, 150)),
        sight=pick(dice, (2, 4, 7, 9, 12)),
        speed=pick(dice, (3, 7, 12, 18)),
        weapon=any_weapon(dice),
        grenades=tuple(any_grenade(dice) for _ in range(dice.roll(0, 4))),
    )


# Generated maps


def generated_setups(seed: int) -> Iterator[tuple[str, BattleStarted]]:
    """Make the battle for a seed, and two more on other kinds of land with other numbers."""
    dice = Dice(seed)
    usual = new_battle(seed)
    yield "as it is", usual
    flat = usual.map
    changed = (
        ("with hills", lambda: with_hills(flat, seed)),
        ("with floors", lambda: with_floors(flat, 2, seed)),
        ("with terraces", lambda: with_terraces(flat)),
        ("with hills and floors", lambda: with_hills(with_floors(flat, 1, seed), seed)),
    )
    for number in range(2):
        name, change = changed[(seed + number) % len(changed)]
        data = change()
        units = [_with_other_numbers(dice, each) for each in usual.units]
        yield (
            name,
            replace(
                usual,
                seed=dice.roll(0, 1 << 30),
                max_turns=pick(dice, (2, 5, 12)),
                rules=any_rules(dice),
                map=data,
                units=tuple(_closer_together(dice, data, units)),
            ),
        )


def _closer_together(dice: Dice, data: MapData, units: Sequence[UnitSetup]) -> list[UnitSetup]:
    """Move everybody to somewhere around one place, because battles start with a long walk."""
    grid = BattleMap(data)
    tiles = [tile for tile in sorted(grid.floors) if grid.standable(tile)]
    x, y, _ = pick(dice, tiles)
    near = sorted(tiles, key=lambda at: (max(abs(at.x - x), abs(at.y - y)), at))[:150]
    places = shuffled(dice, near)
    return [replace(each, position=at) for each, at in zip(units, places, strict=False)]


# Small random battles


class _Site:
    """A small piece of land while things are put on it."""

    def __init__(self, dice: Dice) -> None:
        self.dice = dice
        self.width, self.height = dice.roll(6, 9), dice.roll(6, 9)
        self.tiles: dict[Position, Tile] = {}
        self.obstacles: list[ObstacleData] = []
        self.links: list[Link] = []
        self.structures: list[Structure] = []
        self.taken: set[Position] = set()
        self._ids = count(1)
        self._lay_ground()

    def _lay_ground(self) -> None:
        dice = self.dice
        flat = chance(dice, 40)
        patches = [
            (
                dice.roll(0, self.width - 2),
                dice.roll(0, self.height - 2),
                dice.roll(2, 4),
                pick(dice, (-8, -4, -4, 2, 3, 4, 8, 11)),
            )
            for _ in range(0 if flat else 3)
        ]
        for y, x in product(range(self.height), range(self.width)):
            height, up, rise = 0, 0, 0
            for left, top, size, high in patches:
                if left <= x < left + size and top <= y < top + size:
                    height = high
            if not flat and chance(dice, 8):
                up, rise = dice.roll(0, 3), pick(dice, (2, 4))
            letter = pick(dice, (GRASS,) * 18 + (MUD, MUD, WATER))
            if not chance(dice, 1):
                self.tiles[ground(x, y)] = Tile(x, y, 0, letter, height, up, rise)

    def add(self, kind: Kind, place: Edge | tuple[Position, ...]) -> int:
        """Put something on an edge or on tiles, and return its ID."""
        dice = self.dice
        number = next(self._ids)
        is_edge = isinstance(place, Edge)
        swings_into = None
        if is_edge and kind.starts_open is not None:
            x, y, level, axis = place
            before = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
            swings_into = pick(dice, (Position(x, y, level), before))
        hp = kind.hp if chance(dice, 50) or not kind.hp else dice.roll(1, 12)
        # Hardly anything that shots break carries a building, and no glass is tough.
        toughness = dice.roll(0, UNBREAKABLE) if hp and chance(dice, 20) else kind.toughness
        self.obstacles.append(
            ObstacleData(
                id=number,
                kind=kind.name,
                height=kind.height,
                crossable=kind.crossable,
                cover=kind.cover,
                hp=hp,
                toughness=toughness,
                glass=kind.glass,
                starts_open=kind.starts_open,
                swings_into=swings_into,
                tiles=() if is_edge else place,
                edge=place if is_edge else None,
            )
        )
        if not is_edge:
            self.taken.update(place)
        return number

    def add_wall(self, edge: Edge, letters: str) -> int:
        return self.add(WALLS[pick(self.dice, letters)], edge)

    def build(self) -> None:
        """Put up a building of one to three floors with a roof, unless something is there."""
        dice = self.dice
        width, height = dice.roll(2, 4), dice.roll(2, 3)
        left, top = dice.roll(0, self.width - width), dice.roll(0, self.height - height)
        places = list(product(range(left, left + width), range(top, top + height)))
        if any(Position(x, y, 1) in self.tiles for x, y in places):
            return
        first_link = len(self.links)
        storeys = pick(dice, (1, 1, 2, 3))
        for x, y in places:
            self.tiles[ground(x, y)] = Tile(x, y, 0, INDOORS, 0)
        own = [Position(x, y, 0) for x, y in places]
        for level in range(1, storeys + 1):
            letters = (ROOF,) * 7 + (STEEP_ROOF,)
            for x, y in places:
                if not chance(dice, 8):
                    letter = pick(dice, letters)
                    self.tiles[Position(x, y, level)] = Tile(x, y, level, letter, STOREY * level)
                    own.append(Position(x, y, level))
        parts, supports = self._put_up_walls(own, storeys)
        if chance(dice, 40):
            pillar = self.add(BLOCKS["I"], (Position(*pick(dice, places), 0),))
            parts.append(pillar)
            supports.append(pillar)
        self._add_ways_up(own)
        # Most of them are close to falling, so that a grenade or two are enough.
        needs = len(supports) - pick(dice, (0, 1, 1, 2, 3))
        self.structures.append(
            Structure(
                name=f"House {len(self.structures)}",
                tiles=tuple(own),
                obstacles=tuple(shuffled(dice, parts)),
                links=tuple(range(first_link, len(self.links))),
                supports=tuple(supports),
                needs=max(0, needs),
            )
        )

    def _put_up_walls(self, own: Sequence[Position], storeys: int) -> tuple[list[int], list[int]]:
        dice, inside = self.dice, set(own)
        parts: list[int] = []
        supports: list[int] = []
        for tile in own:
            for dx, dy in DIRECTIONS:
                if Position(tile.x + dx, tile.y + dy, tile.level) in inside:
                    continue
                edge = edge_beside(tile, dx, dy)
                roll = dice.roll(1, 10)
                if tile.level == storeys:
                    if roll <= 6:
                        parts.append(self.add_wall(edge, "is"))
                elif roll <= 5:
                    parts.append(self.add_wall(edge, "-w-y#"))
                    if not tile.level:
                        supports.append(parts[-1])
                elif roll <= 8:
                    parts.append(self.add_wall(edge, "gg()}</"))
        return parts, supports

    def _add_ways_up(self, own: Sequence[Position]) -> None:
        dice = self.dice
        for top in shuffled(dice, [tile for tile in own if tile.level]):
            dx, dy = pick(dice, (*DIRECTIONS, (0, 0)))
            foot = Position(top.x + dx, top.y + dy, top.level - 1)
            if foot in self.tiles and chance(dice, 35):
                kind = pick(dice, ("ladder", "stairs"))
                ends = (foot, top) if chance(dice, 70) else (top, foot)
                self.links.append(Link(a=ends[0], b=ends[1], kind=kind, cost=dice.roll(1, 6)))

    def scatter(self) -> None:
        """Leave walls, doors, glass and other things all over the place, on any level."""
        dice = self.dice
        tiles = sorted(self.tiles)
        for _ in range(dice.roll(3, 9)):
            x, y, level = pick(dice, tiles)
            edge = Edge(x, y, level, pick(dice, (WEST_EDGE, NORTH_EDGE)))
            self.add_wall(edge, "-ggg()()}<fem*]/:")
            if chance(dice, 25):
                # Another one at the same corner, or on the same edge.
                self.add_wall(edge._replace(axis=dice.roll(0, 1)), "g()ef")
        for _ in range(dice.roll(1, 6)):
            tile = pick(dice, tiles)
            dx, dy = pick(dice, DIRECTIONS)
            row = [tile._replace(x=tile.x + dx * i, y=tile.y + dy * i) for i in range(3)]
            place = tuple(row[: dice.roll(1, 3)])
            if self.tiles.keys() >= set(place) and self.taken.isdisjoint(place):
                self.add(BLOCKS[pick(dice, "bcldk!BT")], place)

    def to_map(self) -> MapData:
        """Return the map, half of the time with IDs in any order and a list that is mixed up."""
        dice = self.dice
        obstacles, structures = self.obstacles, self.structures
        if chance(dice, 50):
            old = [obstacle.id for obstacle in obstacles]
            new = dict(zip(old, shuffled(dice, [3 * each + 1 for each in old]), strict=True))
            mixed = [replace(each, id=new[each.id]) for each in obstacles]
            obstacles = shuffled(dice, mixed)
            structures = [
                replace(
                    building,
                    obstacles=tuple(new[each] for each in building.obstacles),
                    supports=tuple(new[each] for each in building.supports),
                )
                for building in structures
            ]
        return MapData(
            name="Rough land",
            width=self.width,
            height=self.height,
            terrain=tuple(
                TERRAIN[letter] for letter in (GRASS, INDOORS, MUD, WATER, ROOF, STEEP_ROOF)
            ),
            tiles=tuple(self.tiles.values()),
            obstacles=tuple(obstacles),
            links=tuple(self.links),
            structures=tuple(structures),
        )


def rough_setup(dice: Dice) -> BattleStarted:
    """Make a small battle on land where a lot is in the way and everybody is close together."""
    site = _Site(dice)
    for _ in range(pick(dice, (0, 1, 1, 2, 2, 3))):
        site.build()
    site.scatter()
    data = site.to_map()
    grid = BattleMap(data)
    free = shuffled(dice, sorted(tile for tile in grid.floors if grid.standable(tile)))
    if len(free) < MOST_UNITS:
        return rough_setup(dice)
    # People upstairs and in buildings are what makes a collapse interesting.
    housed = {tile for building in data.structures for tile in building.tiles}
    free.sort(key=lambda tile: tile not in housed or chance(dice, 50))
    ids = shuffled(dice, range(1, 20))
    sides: list[Side] = [side for side in SIDES for _ in range(dice.roll(1, MOST_UNITS // 2))]
    units = [
        _with_other_numbers(dice, unit(number, side, at))
        for number, side, at in zip(ids, sides, free, strict=False)
    ]
    return BattleStarted(
        format=FORMAT,
        seed=dice.roll(0, 1 << 30),
        max_turns=pick(dice, (1, 2, 4, 8)),
        rules=RULES if chance(dice, 40) else any_rules(dice),
        map=data,
        units=tuple(units),
    )


# Setups that no engine may accept


def bad_setups() -> Iterator[tuple[str, BattleStarted]]:
    """List setups that make no sense, each with what is wrong with it."""
    soldier, alien = unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(5, 1))
    good = BattleStarted(
        format=FORMAT, seed=1, max_turns=3, rules=RULES, map=field(), units=(soldier, alien)
    )
    yield "an older format", replace(good, format=FORMAT - 1)
    yield "two units with the same ID", replace(good, units=(soldier, replace(alien, id=1)))
    together = replace(alien, position=soldier.position)
    yield "two units on the same tile", replace(good, units=(soldier, together))
    yield "a unit with the ID 0", replace(good, units=(soldier, replace(alien, id=0)))
    outside = replace(alien, position=ground(99, 1))
    yield "a unit outside the map", replace(good, units=(soldier, outside))
    crate = replace(field(), obstacles=(_rock(5, 1),))
    yield "a unit inside an obstacle", replace(good, map=crate)
    yield "only soldiers", replace(good, units=(soldier,))
    yield "only aliens", replace(good, units=(alien,))
    yield "nobody", replace(good, units=())
    yield "no turns", replace(good, max_turns=0)
    yield "a unit that is dead already", replace(good, units=(soldier, replace(alien, hp=0)))
    upstairs = replace(alien, position=alien.position._replace(level=1))
    crowded = replace(good, map=_crowded(soldier.position), units=(soldier, upstairs))
    yield "no room below a building", crowded
    tiles = good.map.tiles
    for what, wrong in (
        ("a tile that is there twice", tiles[0]),
        ("a tile outside the map", tiles[0]._replace(x=good.map.width)),
        ("a tile of unknown ground", tiles[0]._replace(level=1, terrain="?")),
    ):
        yield what, replace(good, map=replace(good.map, tiles=(*tiles, wrong)))
    for what, rules in _bad_rules():
        yield what, replace(good, rules=rules)


def _crowded(only: Position) -> MapData:
    """Return a map with a building above water, where only one tile of ground has room."""
    data = field(roof=(Position(5, 1, 1),))
    hut = Structure(
        name="Hut", tiles=(Position(5, 1, 1),), obstacles=(), links=(), supports=(), needs=0
    )

    def flooded(tile: Tile) -> Tile:
        dry = tile.level or tile.position == only
        return tile if dry else tile._replace(terrain=WATER)

    wet = with_tiles(data, flooded)
    return replace(wet, terrain=(*wet.terrain, TERRAIN[WATER]), structures=(hut,))


def _rock(x: int, y: int) -> ObstacleData:
    return ObstacleData(
        id=1,
        kind="rock",
        height=LOW,
        crossable=True,
        cover=0,
        hp=1,
        toughness=0,
        glass=False,
        starts_open=None,
        swings_into=None,
        tiles=(ground(x, y),),
        edge=None,
    )


def _bad_rules() -> Iterator[tuple[str, Rules]]:
    """Set every number to 0 and to more than 100, and list what the rules refuse."""
    for each in fields(Rules):
        for value in (0, 101):
            rules = replace(RULES, **{each.name: value})
            try:
                check_rules(rules)
            except ValueError:
                yield f"{each.name} of {value}", rules
