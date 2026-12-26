"""The orders that go into a battle and the events that come out.

A recording is one event per line. The first event holds the whole setup, and
every order is recorded too, so a recording is enough to run the battle again.
The viewer's TypeScript types are generated from this file, among others.
"""

from dataclasses import dataclass
from typing import ClassVar, Literal

from xpired.map_data import MapData, ObstacleData, Position
from xpired.rules import Rules

# The version of the recordings, which goes up when old ones can no longer be read or no longer
# replay the same. docs/adr/0006-old-saves-keep-working.md says what we promise about old battles.
FORMAT = 17

# Takes the place of a unit's ID in what a side learns, when it has not seen which unit it was. No
# unit has this ID.
UNKNOWN_UNIT = 0

type Side = Literal["soldiers", "aliens"]
type ShotResult = Literal["hit", "critical", "cover", "miss"]
type EndReason = Literal["eliminated", "turn_limit"]

SIDES: tuple[Side, Side] = ("soldiers", "aliens")


# This counts on two teams, and that is right today. It will almost certainly have to change when
# battles can have a third one, such as animals: the rules and the sim engine in Rust change then,
# and a witness has to follow (docs/adr/0003-python-engine-as-witness.md#decision).
def other_side(side: Side) -> Side:
    return "aliens" if side == "soldiers" else "soldiers"


@dataclass(frozen=True, slots=True, kw_only=True)
class Weapon:
    """What a unit fires. The rules read these numbers and never the name.

    - `aim` is added to the unit's own aim.
    - `near` is added to the chance to hit for each tile closer than `close_range` in the rules, and
      `far` is taken off for each tile beyond it.
    - `damage_low` and `damage_high` are the least and the most that a hit takes from the target's
      hp. A critical hit adds `critical_damage` from the rules.
    - `critical` is the chance that a hit is critical, in percent. `flank_critical_bonus` from the
      rules is added when the target is flanked.
    - `clip` is how many shots it holds.
    - `actions` is how many actions a unit must have left to fire. Firing always uses all of them.
    - `reach` is how many tiles away it can hit an enemy that only a teammate sees.
    - `cover_damage` is what it takes from the hp of the target's cover, when it damages that.
    - `tears` means that every shot damages the target's cover, even one that hits or misses.
    """

    name: str
    aim: int
    near: int
    far: int
    damage_low: int
    damage_high: int
    critical: int
    clip: int
    actions: int
    reach: int
    cover_damage: int
    tears: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class Grenade:
    """What a unit throws. The rules read these numbers and never the name.

    - `reach` is how many tiles away it can land.
    - `blast` says who gets hurt: everybody whose squared distance from it is at most this, unless
      something that still stands protects them.
    - `damage` is what each of them loses. No dice are rolled for that.
    - `wall_blast` is the highest squared distance to a tile whose obstacles it damages. Nothing
      protects those on the same level.
    - `wall_damage` is what each of those obstacles loses.
    """

    name: str
    reach: int
    blast: int
    damage: int
    wall_blast: int
    wall_damage: int


@dataclass(frozen=True, slots=True, kw_only=True)
class UnitSetup:
    """Somebody who fights, as they are when the battle starts.

    - `aim` is the chance to hit in percent, before anything changes it.
    - `sight` is how many tiles away it can see.
    - `speed` is the most that all steps of one move together may cost.
    - `grenades` are thrown in this order.
    """

    id: int
    name: str
    side: Side
    position: Position
    hp: int
    aim: int
    sight: int
    speed: int
    weapon: Weapon
    grenades: tuple[Grenade, ...]


@dataclass(frozen=True, slots=True)
class Move:
    tag: ClassVar[str] = "move"
    unit: int
    path: tuple[Position, ...]


@dataclass(frozen=True, slots=True)
class Shoot:
    tag: ClassVar[str] = "shoot"
    unit: int
    target: int


@dataclass(frozen=True, slots=True)
class ThrowGrenade:
    tag: ClassVar[str] = "throw_grenade"
    unit: int
    at: Position


@dataclass(frozen=True, slots=True)
class Overwatch:
    tag: ClassVar[str] = "overwatch"
    unit: int


@dataclass(frozen=True, slots=True)
class Reload:
    tag: ClassVar[str] = "reload"
    unit: int


@dataclass(frozen=True, slots=True)
class UseDoor:
    """Open a closed door beside the unit, or close an open one."""

    tag: ClassVar[str] = "use_door"
    unit: int
    door: int


@dataclass(frozen=True, slots=True)
class EndTurn:
    tag: ClassVar[str] = "end_turn"


type Order = Move | Shoot | ThrowGrenade | Overwatch | Reload | UseDoor | EndTurn


@dataclass(frozen=True, slots=True, kw_only=True)
class BattleStarted:
    tag: ClassVar[str] = "battle_started"
    format: int
    # A whole number from 0 to 2^256 - 1 in digits, because many programs round a JSON number.
    seed: str
    max_turns: int
    rules: Rules
    map: MapData
    units: tuple[UnitSetup, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class TeamBriefed:
    """What a side learns when the battle starts: its own units, and never the seed.

    This takes the place of `battle_started` in what one side knows. A recording never holds it.
    """

    tag: ClassVar[str] = "team_briefed"
    format: int
    side: Side
    max_turns: int
    rules: Rules
    map: MapData
    units: tuple[UnitSetup, ...]


@dataclass(frozen=True, slots=True)
class TurnStarted:
    tag: ClassVar[str] = "turn_started"
    turn: int
    side: Side


@dataclass(frozen=True, slots=True)
class OrderGiven:
    """An order that the rules allowed. `why` is the reason that a bot gave, or empty."""

    tag: ClassVar[str] = "order_given"
    side: Side
    order: Order
    why: str


@dataclass(frozen=True, slots=True)
class UnitMoved:
    tag: ClassVar[str] = "unit_moved"
    unit: int
    to: Position


@dataclass(frozen=True, slots=True)
class SightChanged:
    """Tiles a side can now see or no longer sees.

    A tile's number is x + width * (y + height * level).
    """

    tag: ClassVar[str] = "sight_changed"
    side: Side
    gained: tuple[int, ...]
    lost: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class UnitSpotted:
    """A side can now see an enemy unit."""

    tag: ClassVar[str] = "unit_spotted"
    side: Side
    unit: int


@dataclass(frozen=True, slots=True)
class EnemySighted:
    """What a side learns when it spots an enemy.

    This takes the place of `unit_spotted` in what one side knows. A recording never holds it.
    """

    tag: ClassVar[str] = "enemy_sighted"
    side: Side
    unit: UnitSetup
    hp: int
    overwatch: bool


@dataclass(frozen=True, slots=True)
class UnitLost:
    """A side can no longer see an enemy unit."""

    tag: ClassVar[str] = "unit_lost"
    side: Side
    unit: int


@dataclass(frozen=True, slots=True)
class UnitRevealed:
    """An unseen unit fired or met somebody at a door, so the other side learns something of it.

    After a shot, `at` is the last tile out of view on the way of the shot, and the unit can be
    anywhere behind it. After a blocked door, the unit is there. `side` is the one that learns it,
    and not the side of the unit.
    """

    tag: ClassVar[str] = "unit_revealed"
    side: Side
    unit: int
    at: Position


@dataclass(frozen=True, slots=True, kw_only=True)
class ShotFired:
    """A shot. Its line goes from `start` to `end`.

    One of the two is a tile beside the shooter or the target, if that unit leaned out.
    `cover` is what the target's cover took off the chance to hit.

    A side that does not see the shooter is told None for `chance`, `cover`, `flanked` and `roll`,
    and another `start`: the last tile out of view on the way of the shot.
    """

    tag: ClassVar[str] = "shot_fired"
    unit: int
    target: int
    start: Position
    end: Position
    reaction: bool
    chance: int | None
    cover: int | None
    flanked: bool | None
    roll: int | None
    result: ShotResult


@dataclass(frozen=True, slots=True)
class GrenadeExploded:
    """A grenade went off. It hurt whoever stood on one of the tiles."""

    tag: ClassVar[str] = "grenade_exploded"
    unit: int
    at: Position
    tiles: tuple[Position, ...]


@dataclass(frozen=True, slots=True)
class ObstacleDamaged:
    """An obstacle took damage. It is gone when its hp reaches zero."""

    tag: ClassVar[str] = "obstacle_damaged"
    obstacle: int
    amount: int
    hp: int


@dataclass(frozen=True, slots=True)
class BuildingWeakened:
    """A building lost too many of its supports, so it is about to collapse.

    `building` is its number, counted from 0 in the map's list. It comes down at the end of the
    next turn of `side`, or of its current one. `side` is the one that did not cause it.
    """

    tag: ClassVar[str] = "building_weakened"
    building: int
    side: Side


@dataclass(frozen=True, slots=True)
class BuildingCollapsed:
    """A building came down. Its tiles above the ground, its links and its obstacles are gone.

    `rubble` takes the place of the supports that were still standing, with the same IDs.
    """

    tag: ClassVar[str] = "building_collapsed"
    building: int
    rubble: tuple[ObstacleData, ...]


@dataclass(frozen=True, slots=True)
class DoorUsed:
    """Somebody opened or closed a door, on the way through it or from beside it."""

    tag: ClassVar[str] = "door_used"
    unit: int
    door: int
    is_open: bool


@dataclass(frozen=True, slots=True)
class DoorBlocked:
    """Somebody could not open or close a door, because something is where it swings."""

    tag: ClassVar[str] = "door_blocked"
    unit: int
    door: int


@dataclass(frozen=True, slots=True)
class UnitDamaged:
    tag: ClassVar[str] = "unit_damaged"
    unit: int
    amount: int
    hp: int


@dataclass(frozen=True, slots=True)
class UnitKilled:
    tag: ClassVar[str] = "unit_killed"
    unit: int
    by: int


@dataclass(frozen=True, slots=True)
class OverwatchSet:
    tag: ClassVar[str] = "overwatch_set"
    unit: int


@dataclass(frozen=True, slots=True)
class Reloaded:
    tag: ClassVar[str] = "reloaded"
    unit: int


@dataclass(frozen=True, slots=True)
class BattleEnded:
    tag: ClassVar[str] = "battle_ended"
    winner: Side | None
    reason: EndReason
    turn: int


type Event = (
    BattleStarted
    | TeamBriefed
    | TurnStarted
    | OrderGiven
    | UnitMoved
    | SightChanged
    | UnitSpotted
    | EnemySighted
    | UnitLost
    | UnitRevealed
    | ShotFired
    | GrenadeExploded
    | ObstacleDamaged
    | BuildingWeakened
    | BuildingCollapsed
    | DoorUsed
    | DoorBlocked
    | UnitDamaged
    | UnitKilled
    | OverwatchSet
    | Reloaded
    | BattleEnded
)
