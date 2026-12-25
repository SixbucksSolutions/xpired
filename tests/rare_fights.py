"""Small battles written by hand, for what hardly ever happens by itself."""

from collections.abc import Iterator, Sequence
from dataclasses import replace
from typing import NamedTuple

from helpers import crate, door, field, ground, pane, unit, wall, with_tiles
from landscapes import with_floors
from scenes import (
    CORNER,
    DOOR,
    EAST,
    FAR_EAST,
    FLAT_HOUSE,
    FOOT,
    LOWER,
    STAIRS_UP_AND_UP,
    TARGET,
    THROWER,
    TOP,
    UPPER,
    WEST,
    alien,
    around,
    at,
    divided,
    land_data,
    roof,
    soldier,
    village,
)
from xpired.battle import shot_odds
from xpired.battle_map import BattleMap
from xpired.dice import Dice
from xpired.drawing import ROOF, TERRAIN, WATER
from xpired.events import (
    FORMAT,
    BattleStarted,
    EndTurn,
    Grenade,
    Move,
    Order,
    Overwatch,
    Reload,
    Shoot,
    ThrowGrenade,
    UnitSetup,
    UseDoor,
)
from xpired.map_data import (
    ANYTHING,
    EXPLOSIONS,
    HIGH,
    LOW,
    NORTH_EDGE,
    STOREY,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    Structure,
    Tile,
)
from xpired.rules import RULES, Rules
from xpired.weapons import AUTOCANNON, FRAG, SNIPER_RIFLE


class Refused(NamedTuple):
    """An order in a script that both sim engines have to refuse."""

    order: Order


# A name, how the battle starts, and what to do then. `compare_fights.py` asks both sim engines many
# questions before each order and after the last one, also what each kind of bot would do now. So a
# battle with bots in its name can do without any orders.
type RareFight = tuple[str, BattleStarted, Sequence[Order | Refused]]

# The seed of every battle here. Its first rolls from 1 to 100 are 54, 62, 16, 30, 10 and 62. Many
# people here have 30 hp and not 5, so that a hit does not end the battle.
SEED = 1

# Every shot hits, also on overwatch.
SURE = replace(RULES, lowest_chance=100, highest_chance=100)
# The chance of a shot can be 0.
UNSURE = replace(RULES, lowest_chance=0)
WEAK = Grenade(name="popper", reach=9, blast=2, damage=1, wall_blast=1, wall_damage=1)


def _setup(
    data: MapData, *units: UnitSetup, max_turns: int = 6, rules: Rules = RULES
) -> BattleStarted:
    return BattleStarted(
        format=FORMAT, seed=str(SEED), max_turns=max_turns, rules=rules, map=data, units=units
    )


def rare_fights() -> Iterator[RareFight]:
    yield from _doors()
    yield from _collapses()
    yield from _inside_and_beside()
    yield from _cover()
    yield from _glass()
    yield from _glass_heights()
    yield from _explosions()
    yield from _glass_before_an_explosion()
    yield from _land()
    yield from _turns()
    yield from _bots_at_doors()
    yield from _bots_in_the_open()


def _doors() -> Iterator[RareFight]:
    # Both stand right at the closed door, and neither of them knows about the other.
    hidden = _setup(divided(), soldier(ground(0, 0), 3), soldier(WEST, hp=9), alien(EAST, hp=9))
    yield "door held against a move", hidden, [Move(1, (EAST,)), Move(1, (ground(3, 5),))]
    # The door opens before the step through it. The shot comes in between.
    watched = _setup(
        divided(), soldier(FAR_EAST), alien(WEST, hp=1), alien(ground(0, 0), 10), rules=SURE
    )
    yield (
        "death in a doorway",
        watched,
        [Overwatch(1), EndTurn(), Move(9, (EAST, ground(6, 5)))],
    )
    # The IDs are listed as 3, 2 and 1, and people fire in the order 1, 2, 3.
    several = _setup(
        divided(),
        soldier(FAR_EAST, 3),
        soldier(ground(9, 6), 2),
        soldier(ground(0, 9), 1),
        alien(WEST, hp=30),
        rules=SURE,
    )
    yield (
        "several people on overwatch",
        several,
        [Overwatch(3), Overwatch(2), Overwatch(1), EndTurn(), Move(9, (EAST, ground(6, 5)))],
    )
    # The door that opens first is the one with the lower ID, and then somebody holds the other.
    double = divided(swings_into=EAST)
    extra = replace(door(98, Edge(5, 5, 0, WEST_EDGE)), swings_into=WEST)
    double = replace(double, obstacles=(*double.obstacles, extra))
    yield (
        "double door",
        _setup(double, soldier(WEST, hp=9), alien(EAST, hp=9)),
        [Move(1, (EAST,)), EndTurn(), UseDoor(9, 98), UseDoor(9, DOOR)],
    )
    # Door 3 swings into the tile of whoever uses it, which never stops anybody.
    corner = field(
        replace(door(7, Edge(5, 5, 0, WEST_EDGE)), swings_into=ground(4, 5)),
        door(3, Edge(5, 5, 0, NORTH_EDGE)),
        pane(5, Edge(5, 6, 0, NORTH_EDGE)),
        door(1, Edge(6, 5, 0, WEST_EDGE), is_open=True),
    )
    yield (
        "doors at a corner",
        _setup(corner, soldier(ground(5, 5)), alien(ground(9, 9))),
        [UseDoor(1, 7), UseDoor(1, 3), EndTurn(), EndTurn(), UseDoor(1, 1), UseDoor(1, 7)],
    )


def _collapses() -> Iterator[RareFight]:
    # Four of them are at 10, 5, one above the other from the ground up.
    crowd = (
        alien(Position(10, 5, 3), hp=20),
        alien(Position(9, 5, 2), 10, hp=20),
        alien(Position(10, 5, 2), 11, hp=20),
        alien(roof(10, 5), 12, hp=9),
        alien(ground(10, 5), 13, hp=9),
        alien(ground(10, 9), 14, hp=3),
        alien(roof(8, 9), 15, hp=2),
    )
    # Which tiles of the upper floors are holes is up to the dice.
    needed = {each.position for each in crowd}
    towers = (with_floors(village(4, 9), seed=seed) for seed in range(100))
    tall = next(each for each in towers if needed <= {tile.position for tile in each.tiles})
    # The second building is broken first. The first one still has to fall first, because the order
    # of the map's list counts.
    break_both = [ThrowGrenade(2, ground(7, 9)), ThrowGrenade(1, TARGET), EndTurn(), EndTurn()]
    other = replace(
        RULES,
        rubble_height=6,
        rubble_hp=2,
        rubble_toughness=ANYTHING,
    )
    for name, rules in (("", RULES), (" under other rules", other)):
        yield (
            f"two tall buildings fall on a crowd{name}",
            _setup(tall, THROWER, soldier(ground(2, 9), 2), *crowd, rules=rules),
            break_both,
        )
    yield (
        "each team breaks a building",
        _setup(
            village(4, 9),
            THROWER,
            alien(ground(2, 9)),
            soldier(roof(9, 9), 2),
            alien(roof(9, 4), 8),
        ),
        [ThrowGrenade(1, TARGET), EndTurn(), ThrowGrenade(9, ground(7, 9)), EndTurn(), EndTurn()],
    )
    yield (
        "a building falls on the last of both teams",
        _setup(village(4), soldier(ground(10, 4), hp=9), alien(roof(10, 5), hp=9)),
        [ThrowGrenade(1, TARGET), EndTurn(), EndTurn()],
    )
    yield (
        "a building falls when time runs out",
        _setup(village(4), THROWER, alien(ground(10, 5), hp=30), max_turns=1),
        [ThrowGrenade(1, TARGET), EndTurn(), EndTurn()],
    )
    yield (
        "a building falls and time runs out",
        _setup(village(4), THROWER, alien(ground(12, 5), hp=30), max_turns=1),
        [ThrowGrenade(1, TARGET), EndTurn(), EndTurn()],
    )
    hut = village(4)
    (building,) = hut.structures
    # Any shot breaks these walls, and the hut needs every one of them. The map generator never
    # builds such a hut.
    brittle = replace(
        hut,
        obstacles=tuple(replace(each, toughness=ANYTHING, hp=1) for each in hut.obstacles),
        structures=(replace(building, needs=len(building.supports)),),
    )
    gunner = replace(soldier(ground(2, 4)), weapon=AUTOCANNON)
    yield (
        "a shot breaks a building",
        _setup(brittle, gunner, alien(ground(6, 4), hp=30)),
        [Shoot(1, 9), EndTurn(), EndTurn()],
    )
    yield (
        "a shot on overwatch breaks a building",
        _setup(brittle, gunner, alien(ground(7, 4), hp=30), rules=SURE),
        [Overwatch(1), EndTurn(), Move(9, (ground(6, 4), ground(6, 5))), EndTurn()],
    )


def _inside_and_beside() -> Iterator[RareFight]:
    # Only the top floor belongs to the building. The terrace below it stays, and so does whoever is
    # there or on the ground.
    terrace = tuple(Position(x, y, 1) for x in (6, 7, 8) for y in (4, 5))
    data = field(wall(1, Edge(6, 5, 0, WEST_EDGE), HIGH), roof=terrace)
    top = Tile(7, 5, 2, ROOF, 2 * STOREY)
    building = Structure(
        name="Hut on a terrace",
        tiles=(top.position,),
        obstacles=(),
        links=(),
        supports=(1,),
        needs=1,
    )
    data = replace(data, tiles=(*data.tiles, top), structures=(building,))
    below = alien(roof(7, 5), 8, hp=9), alien(ground(7, 5), 7, hp=9)
    yield (
        "a hut falls and the terrace below it stays",
        _setup(data, THROWER, alien(top.position, hp=9), *below),
        [ThrowGrenade(1, ground(5, 5)), EndTurn(), EndTurn()],
    )
    # Soldier 2 sees the aliens and goes away. Then alien 8 leaves the building and alien 7 goes in,
    # and nobody notices.
    yield (
        "a building falls on whoever is in there out of sight",
        _setup(
            village(4),
            replace(THROWER, sight=5),
            replace(soldier(ground(14, 5), 2), sight=5),
            alien(roof(10, 5), hp=9),
            alien(ground(10, 5), 8, hp=9),
            alien(ground(11, 6), 7, hp=9),
        ),
        [
            ThrowGrenade(1, TARGET),
            Move(2, tuple(ground(14, y) for y in (6, 7, 8, 9, 10, 11))),
            EndTurn(),
            Move(8, (ground(10, 6),)),
            Move(8, (ground(9, 7), ground(9, 8))),
            Move(7, (ground(10, 6), ground(10, 5))),
            EndTurn(),
        ],
    )
    # The windows in the west are glass here, and the hut needs all of its supports.
    hut = village(4)
    (building,) = hut.structures
    west = {each.id for each in hut.obstacles if each.edge in (_west(4), _west(5))}
    fragile = replace(
        hut,
        obstacles=tuple(
            each if each.id not in west else pane(each.id, _west(each.edge.y if each.edge else 0))
            for each in hut.obstacles
        ),
        structures=(replace(building, needs=len(building.supports)),),
    )
    weak = replace(THROWER, grenades=(replace(WEAK, wall_damage=0),))
    yield (
        "a grenade breaks a building with the glass on its way",
        _setup(fragile, weak, alien(ground(8, 5), hp=9)),
        [ThrowGrenade(1, ground(7, 4)), EndTurn(), EndTurn()],
    )


def _glass_before_an_explosion() -> Iterator[RareFight]:
    # Without the pane that the grenade breaks on its way, somebody at the target could lean out and
    # see the upper floor. So the explosion breaks the wall up there that protects unit 9.
    walls = (
        wall(1, Edge(0, 1, 0, NORTH_EDGE), HIGH),
        wall(2, Edge(2, 1, 0, WEST_EDGE), HIGH),
        pane(3, Edge(2, 1, 0, NORTH_EDGE)),
        pane(4, Edge(1, 2, 0, WEST_EDGE)),
        wall(5, Edge(2, 2, 0, WEST_EDGE), HIGH),
        wall(6, Edge(1, 0, 1, WEST_EDGE), LOW),
        wall(7, Edge(2, 0, 1, WEST_EDGE), LOW),
        wall(8, Edge(1, 1, 1, NORTH_EDGE), HIGH),
    )
    heights = ((4, 0, 4), (4, 2, 2), (4, 0, 2))
    small = field(*walls, roof=(roof(1, 0),))
    small = replace(
        small,
        width=3,
        height=3,
        tiles=tuple(
            tile if tile.level else tile._replace(height=heights[tile.y][tile.x])
            for tile in small.tiles
            if tile.x < 3 and tile.y < 3
        ),
    )
    yield (
        "a grenade that breaks glass and then a wall upstairs",
        _setup(small, soldier(ground(1, 0)), alien(roof(1, 0))),
        [ThrowGrenade(1, ground(2, 1))],
    )


def _west(row: int) -> Edge:
    """Return the west side of the hut in one of its rows."""
    return Edge(6, row, 0, WEST_EDGE)


def _cover() -> Iterator[RareFight]:
    beside = Edge(6, 5, 0, WEST_EDGE)
    kinds = {
        "a crate": crate(1, 5, 5, LOW, hp=9),
        "a wall": wall(1, beside, LOW, hp=9),
        "a door": door(1, beside, LOW),
        "a wall that is too tough": wall(1, beside, LOW, hp=9, toughness=EXPLOSIONS),
    }
    target = alien(ground(6, 5), hp=30)
    # Steps behind the cover, and is shot at there.
    walker = replace(target, position=ground(7, 5))
    rifleman = unit(2, "soldiers", ground(1, 6), aim=0)
    gunner = replace(unit(1, "soldiers", ground(1, 5), AUTOCANNON), aim=0)
    for name, obstacle in kinds.items():
        # The chance to hit is 0 and the cover is 99. So every roll but a 100 hits the cover.
        setup = _setup(field(replace(obstacle, cover=99)), gunner, rifleman, walker, rules=UNSURE)
        yield (
            f"cover behind {name}",
            setup,
            [Overwatch(2), EndTurn(), Move(9, (target.position,)), EndTurn(), Shoot(2, 9)],
        )
    for name in ("a crate", "a wall that is too tough"):
        # Whoever has cover of less than 20 is flanked all the same.
        thin = field(replace(kinds[name], cover=10))
        poor = _setup(thin, gunner, rifleman, target, rules=SURE)
        yield f"poor cover behind {name}", poor, [Shoot(1, 9), Shoot(2, 9)]
    # The same dice as in the battle, so this is what the shot will roll. It is exactly the last
    # number that still hits the cover.
    exact = replace(crate(1, 5, 5, LOW, hp=9), cover=Dice(SEED, "battle").roll(1, 100))
    yield (
        "a shot that just hits the cover",
        _setup(field(exact), gunner, target, rules=UNSURE),
        [Shoot(1, 9)],
    )
    # Two crates protect equally well, and the one in the north comes first.
    corner = field(crate(2, 6, 4, LOW, hp=30), crate(1, 7, 5, LOW, hp=30))
    northeast = replace(gunner, position=ground(10, 1))
    # What stands on a tile comes before a wall on the edge, whatever their IDs are.
    both = field(wall(1, beside, LOW, hp=30), crate(2, 5, 5, LOW, hp=30))
    yield "a crate before a wall", _setup(both, gunner, target), [Shoot(1, 9)]
    yield "two equal crates", _setup(corner, northeast, target), [Shoot(1, 9)]
    # A step in the ground protects as well as the bars on top of it, and it comes first.
    bars = field(wall(1, Edge(6, 5, 0, WEST_EDGE), 0, hp=30))
    ledge = with_tiles(bars, lambda tile: tile._replace(height=4 if tile.x > 5 else 0))
    above = replace(gunner, position=ground(9, 5))
    below = alien(ground(5, 5), hp=30)
    yield "bars on a ledge", _setup(ledge, above, below), [Shoot(1, 9)]
    # The shot shatters the glass before it could damage it as cover.
    glass = replace(pane(1, beside), cover=40)
    yield "cover that shatters", _setup(field(glass), gunner, target), [Shoot(1, 9)]
    blank = " " * 11
    # The container is 8 high and the ditch is 4 deep. What sticks out is only enough for low cover.
    # The second shot has none in its way, because its target is not right beside the ditch.
    ditch = land_data(["++-++"], [blank, "     C     ", blank])
    yield (
        "a container in a ditch",
        _setup(ditch, soldier(ground(4, 0)), alien(ground(1, 0), hp=30)),
        [Shoot(1, 9), EndTurn(), Shoot(9, 1)],
    )


def _glass() -> Iterator[RareFight]:
    # A diagonal shot goes exactly through the corner between the tiles 4, 4 and 5, 5, and both ways
    # around that corner have to be looked at. `first` and `second` are on one of them, east and
    # then south, and `third` and `fourth` on the other one.
    first, second = Edge(5, 4, 0, WEST_EDGE), Edge(5, 5, 0, NORTH_EDGE)
    third, fourth = Edge(4, 5, 0, NORTH_EDGE), Edge(5, 5, 0, WEST_EDGE)
    # No arc gets through a ceiling. So the grenade has to take the same line as the shot.
    ceiling = tuple(Position(x, y, 1) for x in range(12) for y in range(12))
    layouts: dict[str, tuple[ObstacleData, ...]] = {
        "one way": (pane(1, first),),
        "both ways": (pane(4, first), pane(2, third)),
        "every edge": (pane(4, first), pane(2, second), pane(3, third), pane(1, fourth)),
        "tough glass": (pane(4, first, hp=0), pane(2, third, hp=7)),
        "glass or a wall": (pane(1, first, hp=30), wall(9, third, HIGH, hp=99)),
    }
    layouts["tough glass"] = tuple(
        replace(glass, toughness=UNBREAKABLE) for glass in layouts["tough glass"]
    )
    for name, obstacles in layouts.items():
        setup = _setup(
            field(*obstacles, roof=ceiling),
            soldier(ground(3, 3)),
            soldier(ground(2, 2), 2),
            alien(ground(6, 6), hp=30),
            alien(ground(7, 7), 8, hp=30),
        )
        yield f"a shot at a corner with {name}", setup, [Shoot(1, 9), Shoot(2, 8)]
        yield f"a throw at a corner with {name}", setup, [ThrowGrenade(1, ground(6, 6))]
    # Glass above glass: only the pane that the line goes through breaks.
    decks = tuple(Position(x, y, 1) for x in (2, 3, 7, 8) for y in (4, 5))
    stacked = field(
        pane(3, Edge(3, 5, 0, WEST_EDGE)),
        pane(2, Edge(3, 5, 1, WEST_EDGE)),
        pane(1, Edge(8, 5, 1, WEST_EDGE)),
        roof=decks,
    )
    yield (
        "glass on two floors",
        _setup(stacked, soldier(roof(2, 5)), alien(roof(8, 5), hp=30), alien(ground(8, 5), 8)),
        [Shoot(1, 9), EndTurn(), ThrowGrenade(9, roof(2, 5))],
    )
    # High above the wall between the two, a pane stands on a floor that nothing else is near.
    over = field(
        *(wall(y + 10, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12)),
        pane(1, Edge(5, 5, 2, WEST_EDGE)),
    )
    over = replace(over, tiles=(*over.tiles, over.tiles[0]._replace(x=5, y=5, level=2, height=16)))
    yield (
        "a grenade breaks glass in an arc",
        _setup(over, soldier(ground(2, 5)), soldier(ground(9, 11), 2), alien(ground(8, 5))),
        [ThrowGrenade(1, ground(8, 5))],
    )
    # Straight ahead there is glass. A pillar and a ceiling leave one other way, which is to lean
    # out to the north.
    glass = [pane(y + 1, Edge(4, y, 0, WEST_EDGE)) for y in range(5, 12)]
    pillar = (crate(30, 3, 6, HIGH), wall(31, Edge(3, 5, 0, WEST_EDGE), HIGH))
    yield (
        "a grenade flies around glass",
        _setup(field(*glass, *pillar, roof=ceiling), soldier(ground(3, 5)), alien(ground(8, 5))),
        [ThrowGrenade(1, ground(8, 5))],
    )


def _glass_heights() -> Iterator[RareFight]:
    """Let a shot pass exactly at the lower and the upper end of a glass wall.

    The line is as high as the eyes, 6 above the ground. Glass that is 6 high ends right there and
    stays whole, and with 7 it breaks. On a ridge, the glass begins higher up: at 5 the line goes
    through it, and at 6 it touches the lower end, which breaks it too.
    """
    glass = pane(1, Edge(5, 5, 0, WEST_EDGE))
    units = soldier(ground(2, 5)), alien(ground(8, 5), hp=30)
    eyes = RULES.eye_height
    for height in (eyes, eyes + 1):
        rules = replace(RULES, glass_height=height)
        yield f"glass {height} high", _setup(field(glass), *units, rules=rules), [Shoot(1, 9)]
    for height in (eyes - 1, eyes):
        ridge = with_tiles(
            field(glass), lambda tile, top=height: tile._replace(height=top if tile.x == 5 else 0)
        )
        yield f"glass on a ridge {height} high", _setup(ridge, *units), [Shoot(1, 9)]


def _explosions() -> Iterator[RareFight]:
    here = ground(5, 5)
    yield (
        "a grenade kills the last of both teams",
        _setup(field(), soldier(here, hp=3), alien(ground(6, 5), hp=2)),
        [ThrowGrenade(1, here)],
    )
    # The list of obstacles is not in the order of their IDs, which is the order of the damage.
    row = [crate(number, x, 4, LOW, hp=hp) for number, x, hp in ((8, 4, 1), (3, 5, 9), (5, 6, 8))]
    log = replace(crate(2, 4, 7, LOW, hp=1), tiles=(ground(4, 7), ground(5, 7), ground(6, 7)))
    walls = [
        wall(7, Edge(7, 5, 0, WEST_EDGE), HIGH, hp=9),
        wall(4, Edge(7, 5, 0, WEST_EDGE), LOW, hp=1),
        wall(6, Edge(7, 6, 0, WEST_EDGE), HIGH, hp=1),
    ]
    thrower = replace(soldier(ground(1, 5), hp=9), grenades=(WEAK, FRAG, FRAG))
    yield (
        "several grenades on several things",
        _setup(
            field(*row, *walls, log), thrower, alien(ground(7, 5), hp=20), alien(ground(7, 6), 8)
        ),
        [ThrowGrenade(1, here), EndTurn(), EndTurn(), ThrowGrenade(1, here)],
    )


def _land() -> Iterator[RareFight]:
    gunner = replace(soldier(ground(0, 1), hp=30), weapon=AUTOCANNON)
    # One alien stands in a ditch, where the ground is its cover. Another one stands 8 higher than
    # the soldier, which is just enough for the height bonus, and the last one 7 higher, which is
    # not.
    cliffs = land_data(["++++-+487+>4"] * 3, [" " * 25] * 7)
    yield (
        "shots at people below the ground",
        _setup(
            cliffs,
            gunner,
            alien(ground(4, 1), hp=30),
            alien(ground(7, 1), 8, hp=30),
            alien(ground(8, 1), 7, hp=30),
        ),
        [Shoot(1, 9), EndTurn(), Shoot(8, 1), Shoot(9, 1), EndTurn(), Reload(1), Shoot(1, 9)],
    )
    house = around(FLAT_HOUSE)
    yield (
        "a fight on the stairs",
        _setup(house, soldier(FOOT, hp=20), alien(TOP, hp=20)),
        [
            Shoot(1, 9),
            EndTurn(),
            ThrowGrenade(9, LOWER),
            EndTurn(),
            Move(1, (LOWER, UPPER)),
            EndTurn(),
            Move(9, (UPPER._replace(x=TOP.x, y=TOP.y + 1, level=1),)),
            EndTurn(),
            Move(1, (TOP,)),
        ],
    )
    yield (
        "stairs over stairs",
        # The second soldier goes up from the first floor to the second. Until then, the upper
        # stairs hide it from the alien behind them.
        _setup(
            around(STAIRS_UP_AND_UP),
            soldier(FOOT, hp=20),
            soldier(at(4, 2, 1), 2, hp=20),
            alien(TOP, hp=20),
            alien(at(1, 2, 1), 8, hp=20),
        ),
        [Move(2, (at(3, 2, 1), at(2, 2, 1), at(1, 2, 2))), EndTurn()],
    )
    # A sniper rifle reaches 18 tiles, and this soldier sees only 3.
    sniper = replace(soldier(ground(0, 0)), sight=3, weapon=SNIPER_RIFLE)
    yield (
        "a target that only a teammate sees",
        _setup(field(), sniper, soldier(ground(9, 11), 2), alien(ground(10, 10), hp=30)),
        [Shoot(1, 9)],
    )

    # One target is exactly as far away as the weapon reaches: 8 to the east and 6 to the south are
    # 10. The other one is a little farther away: 10 to the east and 1 to the south.
    just = replace(sniper, weapon=replace(SNIPER_RIFLE, reach=10))
    yield (
        "a target at the end of the reach",
        _setup(
            field(),
            just,
            soldier(ground(8, 9), 2),
            alien(ground(8, 6), hp=30),
            alien(ground(10, 1), 8, hp=30),
        ),
        [Refused(Shoot(1, 8)), Shoot(1, 9)],
    )


def _turns() -> Iterator[RareFight]:
    # Without ammunition and with too few actions, the sim engine names the actions.
    single = replace(soldier(ground(2, 5), hp=30), weapon=replace(SNIPER_RIFLE, clip=1))
    yield (
        "several reasons to refuse",
        _setup(field(), single, alien(ground(8, 5), hp=30)),
        [
            Shoot(1, 9),
            EndTurn(),
            EndTurn(),
            Refused(Overwatch(1)),
            Move(1, (ground(2, 6),)),
            Refused(Overwatch(1)),
            Refused(Shoot(1, 9)),
            Refused(Shoot(1, 1)),
        ],
    )
    yield (
        "nothing happens until time runs out",
        _setup(field(), soldier(ground(0, 0)), alien(ground(11, 11)), max_turns=2),
        [EndTurn()] * 4,
    )
    # The alien goes behind a wall, and later nobody is where it was last seen.
    behind = _setup(
        field(*CORNER),
        replace(soldier(ground(5, 7), hp=30), sight=4),
        alien(ground(7, 7), hp=30),
        alien(ground(11, 0), 8, sight=2),
    )
    around_it = tuple(ground(7, y) for y in (6, 5))
    away = tuple(ground(x, 4) for x in (8, 9, 10))
    yield (
        "somebody is not where they were last seen",
        behind,
        [
            EndTurn(),
            Move(9, around_it),
            Move(9, (ground(7, 4), *away)),
            EndTurn(),
            Move(1, (ground(6, 7), ground(7, 7))),
        ],
    )


def _bots_at_doors() -> Iterator[RareFight]:
    """Bring bots to doors that somebody unseen holds. They are asked before every order."""
    near, far = soldier(WEST, hp=9), soldier(ground(1, 5), 3, hp=9)
    # Trying the door tells both sides who is behind it. After two ends of a turn, the
    # soldiers have their turn again, with new actions.
    find_out = [UseDoor(1, DOOR), EndTurn(), EndTurn()]
    yield "bots at a held door", _setup(divided(), near, alien(EAST, hp=9)), find_out
    yield (
        "bots on the way to a held door",
        _setup(divided(), near, far, alien(EAST, hp=9)),
        [UseDoor(1, DOOR), Move(1, (ground(3, 4),)), EndTurn(), EndTurn()],
    )
    room = divided()
    crated = replace(room, obstacles=(*room.obstacles, crate(50, EAST.x, EAST.y, LOW)))
    yield (
        "a door that something stands behind",
        _setup(crated, near, alien(FAR_EAST, hp=9)),
        [Refused(UseDoor(1, DOOR))],
    )
    # Only somebody on the other side sees an enemy, and the way there leads through the door.
    scout = replace(soldier(ground(9, 0), 2, hp=9), sight=3, aim=10)
    prey = replace(alien(ground(11, 1), 8, hp=9), aim=10)
    yield (
        "a better tile behind a held door",
        _setup(divided(), near, scout, alien(EAST, hp=9), prey, max_turns=20),
        # In the end, the bots have waited so long that they try the door.
        [*find_out, *[EndTurn()] * 30],
    )
    # The wall has a low end now. A shot over it from this side is best for a careful bot, while the
    # best tile for a hunter is still behind the door.
    low_end = replace(wall(1, Edge(5, 0, 0, WEST_EDGE), LOW), crossable=False)
    with_low_end = replace(
        room, obstacles=tuple(low_end if each.id == 1 else each for each in room.obstacles)
    )
    yield (
        "a better tile behind a held door, and another on this side",
        _setup(with_low_end, near, scout, alien(EAST, hp=9), prey),
        find_out,
    )
    # Nobody can get into the corner where the alien is, and everything else is in view.
    corner = (Edge(1, 0, 0, WEST_EDGE), Edge(0, 1, 0, NORTH_EDGE))
    closed = field(*(wall(number, edge, HIGH) for number, edge in enumerate(corner, start=1)))
    yield (
        "bots with nowhere left to search",
        _setup(closed, replace(soldier(ground(6, 6)), sight=20), alien(ground(0, 0))),
        [EndTurn()],
    )
    yield from _bots_in_a_falling_building()


def _bots_in_a_falling_building() -> Iterator[RareFight]:
    # The alien finds out that somebody holds the only door. Then a grenade makes holes in the
    # walls, and it can leave through one of those.
    outside = ground(10, 6)
    hut = village(4, door="(")
    obstacles = tuple(
        each if each.starts_open is None else replace(each, swings_into=outside)
        for each in hut.obstacles
    )
    exit_door = next(each.id for each in obstacles if each.starts_open is not None)
    yield (
        "somebody holds the door of a building that will collapse",
        _setup(
            replace(hut, obstacles=obstacles),
            THROWER,
            soldier(outside, 2, hp=9),
            alien(ground(10, 5), hp=9),
        ),
        [
            EndTurn(),
            UseDoor(9, exit_door),
            EndTurn(),
            ThrowGrenade(1, TARGET),
            EndTurn(),
        ],
    )
    # The door is open, so it does not matter that somebody stood in its way.
    open_hut = replace(
        hut,
        obstacles=tuple(
            each if each.id != exit_door else replace(each, starts_open=True) for each in obstacles
        ),
    )
    yield (
        "somebody was seen in an open door of a building that will collapse",
        _setup(
            open_hut,
            THROWER,
            soldier(outside, 2, hp=9),
            replace(alien(ground(10, 5), hp=30), sight=1),
        ),
        [
            EndTurn(),
            Move(9, (ground(10, 4),)),
            EndTurn(),
            ThrowGrenade(1, TARGET),
            EndTurn(),
        ],
    )
    yield (
        "a search in a building that will collapse",
        _setup(village(4), THROWER, replace(alien(ground(8, 9), hp=9), sight=2)),
        [ThrowGrenade(1, TARGET), EndTurn()],
    )
    # A ladder costs 4, and one action has to be enough for each step. So 2 and 3 are too slow,
    # although two actions together would do.
    for speed in (2, 3, 4):
        yield (
            f"a ladder out of a building that will collapse, at speed {speed}",
            _setup(village(4), THROWER, alien(roof(6, 4), speed=speed, hp=9)),
            [ThrowGrenade(1, TARGET), EndTurn()],
        )


def _bots_in_the_open() -> Iterator[RareFight]:
    yield from _bots_at_a_limit()
    yield from _bots_that_search()
    # Nobody has a good shot for so long that the bots move closer. Two enemies are equally near.
    crowd = (
        replace(each, aim=1, grenades=())
        for each in (soldier(ground(5, 0)), alien(ground(8, 8), 8), alien(ground(2, 8)))
    )
    yield (
        "a long wait for a good shot",
        _setup(field(), *crowd, max_turns=20),
        [EndTurn()] * 32,
    )
    empty = replace(soldier(ground(2, 5), hp=9), weapon=replace(SNIPER_RIFLE, clip=0))
    yield (
        "a weapon that never holds anything",
        _setup(field(), empty, alien(ground(8, 5), hp=9)),
        [Refused(Reload(1)), EndTurn()],
    )
    sniper = replace(soldier(ground(0, 0)), sight=3, weapon=SNIPER_RIFLE)
    # A sniper stays behind while somebody else is at most 5 tiles away (`SNIPER_GAP`).
    for x in (5, 6):
        yield (
            f"a sniper {x} tiles behind the others",
            _setup(field(), sniper, replace(soldier(ground(x, 0), 2), sight=3), alien(TARGET)),
            [],
        )


def _bots_at_a_limit() -> Iterator[RareFight]:
    """Give somebody a chance to hit that is around a limit of the bots.

    With a chance below 45 (`POOR_SHOT`), they throw a grenade instead. From 25 on (`lowest_shot`),
    a shot is worth firing. `usual` is the chance without any change, so what is missing goes into
    the aim.
    """
    here, there = ground(2, 5), ground(8, 5)
    usual = shot_odds(BattleMap(field()), soldier(here), here, there).chance
    for chance in (44, 45):
        gunner = soldier(here)
        yield (
            f"a grenade or a shot with a chance of {chance}",
            _setup(field(), replace(gunner, aim=gunner.aim + chance - usual), alien(there, hp=30)),
            [],
        )
    # The sniper could hide behind a wall instead of firing.
    shelter = field(*(wall(y, Edge(3, y, 0, WEST_EDGE), HIGH) for y in (6, 7, 8)))
    sniper = replace(soldier(here), weapon=SNIPER_RIFLE, grenades=())
    usual = shot_odds(BattleMap(shelter), sniper, here, there).chance
    for chance in (24, 25):
        yield (
            f"a sniper with a chance of {chance}",
            _setup(
                shelter,
                replace(sniper, aim=sniper.aim + chance - usual),
                replace(alien(there, hp=30), aim=150, grenades=(), weapon=AUTOCANNON),
            ),
            [],
        )


def _bots_that_search() -> Iterator[RareFight]:
    # Two enemies that are out of view now are equally far away.
    blind = (replace(alien(ground(x, 6), number), sight=1) for x, number in ((8, 8), (2, 9)))
    yield (
        "two last known positions at the same distance",
        _setup(field(), replace(soldier(ground(5, 4), hp=9), sight=4), *blind),
        [Move(1, tuple(ground(5, y) for y in (3, 2, 1, 0))), EndTurn(), EndTurn()],
    )
    # A bot searches straight across the map first, then the middle, and then the four corners. The
    # squad already sees the first of these places, so it goes on to the next one.
    for name, places in (
        ("the middle", ((7, 4), (1, 8))),
        ("the third corner", ((6, 7), (6, 6), (3, 3), (8, 3))),
    ):
        squad = [
            replace(soldier(ground(x, y), number), sight=1)
            for number, (x, y) in enumerate(places, start=1)
        ]
        yield f"a search that starts at {name}", _setup(field(), *squad, alien(ground(0, 0))), []
    # Nobody ever finds the alien on the roof, so the bot looks everywhere. A crate stands on each
    # corner and on the middle, so it has to search beside them.
    hidden = Position(1, 9, 1)
    in_the_way = [
        crate(number, x, y, LOW)
        for number, (x, y) in enumerate(((3, 3), (8, 3), (8, 8), (3, 8), (6, 6)), start=1)
    ]
    yield (
        "a search all over the map with something in the way",
        _setup(
            field(*in_the_way, roof=(hidden,)),
            replace(soldier(ground(1, 1)), sight=1),
            replace(alien(hidden), sight=1),
            max_turns=20,
        ),
        [],
    )
    # Nobody can stand on the ground, so there is no place to search.
    roofs = tuple(Position(x, y, 1) for x in (2, 3, 4, 8, 9) for y in (4, 5))
    flood = with_tiles(
        field(roof=roofs), lambda tile: tile if tile.level else tile._replace(terrain=WATER)
    )
    flood = replace(flood, terrain=(*flood.terrain, TERRAIN[WATER]))
    near = (
        replace(each, sight=1)
        for each in (soldier(Position(2, 4, 1)), alien(Position(9, 5, 1), hp=9))
    )
    yield "nothing but roofs above water", _setup(flood, *near), []
