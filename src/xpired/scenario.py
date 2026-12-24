"""Who fights: four soldiers against five aliens, on a different map for every seed."""

from collections.abc import Iterable

from xpired.dice import seed_to_text
from xpired.events import FORMAT, BattleStarted, UnitSetup, Weapon
from xpired.map_data import Position
from xpired.rules import RULES
from xpired.terrain import generate
from xpired.weapons import AUTOCANNON, FRAG, RIFLE, SHARD_GUN, SHOTGUN, SNIPER_RIFLE

MAX_TURNS = 20

SOLDIERS = (
    ("Vega", SHOTGUN),
    ("Kowalski", AUTOCANNON),
    ("Okafor", RIFLE),
    ("Lindqvist", SNIPER_RIFLE),
)
ALIENS = ("Lurker A", "Lurker B", "Lurker C", "Lurker D", "Lurker E")


def _soldier(unit_id: int, name: str, position: Position, weapon: Weapon) -> UnitSetup:
    # Everybody sees less far than in XCOM on purpose, and aliens see a little farther than
    # soldiers.
    return UnitSetup(
        id=unit_id,
        name=name,
        side="soldiers",
        position=position,
        hp=5,
        aim=70,
        sight=9,
        speed=12,
        weapon=weapon,
        grenades=(FRAG,),
    )


def _alien(unit_id: int, name: str, position: Position) -> UnitSetup:
    return UnitSetup(
        id=unit_id,
        name=name,
        side="aliens",
        position=position,
        hp=4,
        aim=65,
        sight=11,
        speed=14,
        weapon=SHARD_GUN,
        grenades=(),
    )


def squads(soldiers: Iterable[Position], aliens: Iterable[Position]) -> tuple[UnitSetup, ...]:
    """Return everybody who fights, given where each squad starts."""
    return (
        *(
            _soldier(number, name, position, weapon)
            for number, ((name, weapon), position) in enumerate(
                zip(SOLDIERS, soldiers, strict=True), start=1
            )
        ),
        *(
            _alien(number, name, position)
            for number, (name, position) in enumerate(
                zip(ALIENS, aliens, strict=True), start=len(SOLDIERS) + 1
            )
        ),
    )


def new_battle(seed: int) -> BattleStarted:
    """Set up the battle for a seed. The same seed always gives the same one."""
    terrain = generate(seed)
    return BattleStarted(
        format=FORMAT,
        seed=seed_to_text(seed),
        max_turns=MAX_TURNS,
        rules=RULES,
        map=terrain.map,
        units=squads(terrain.soldiers, terrain.aliens),
    )
