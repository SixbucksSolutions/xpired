"""The set of rules that a battle starts with.

A battle saves the whole set beside its map and its units, and keeps it until the end. A new
version of the game can then change the rules for new battles only. What belongs to one weapon,
grenade, unit, obstacle, link or kind of ground is saved there instead.

docs/rules.md says what the rules do with these numbers, and docs/adr/0006-old-saves-keep-working.md
what we promise about old battles.
"""

from dataclasses import asdict, dataclass

from xpired.map_data import EXPLOSIONS, HIGH, HIGH_COVER, LOW, LOW_COVER, STOREY, UNBREAKABLE


@dataclass(frozen=True, slots=True, kw_only=True)
class Rules:
    """A set of rules. Everything in it is the same for the whole battle.

    `version` is a name for people. It stands for everything about balance that a new battle starts
    with, and so also for what is saved with the weapons, grenades, units and obstacles, the ground
    and the ladders. It goes up when any of that changes. No rule and no bot reads it.

    Chances are in percent, distances in tiles and heights on the scale of the map. Somebody on
    a tile is as high as its middle.

    Turns:

    - `actions_per_turn` is how many actions each unit gets when the turn of its side starts.

    The chance to hit is the aim of the unit and its weapon, minus the target's cover, with these
    changes in this order:

    - `close_range` is the distance at which a weapon's `near` and `far` add nothing. It is
      compared with the distance between the two tiles, rounded down.
    - `height_bonus` is added when the shooter is at least `bonus_height` higher than the target.
    - `reaction_percent` is how much of the chance is left for a shot on overwatch, rounded down.
    - `lowest_chance` and `highest_chance` are the limits for the result.

    Critical hits:

    - `flank_critical_bonus` is added to a weapon's chance of one when the target is flanked.
    - `critical_damage` is added to the damage.

    Cover:

    - `low_cover` and `high_cover` are what the ground takes off the chance to hit. Rubble gives
      low cover. Anybody with less than `low_cover` is flanked.
    - `cliff_height` is how much higher the ground beside somebody has to be to give high cover.
      Ground that is not that high gives low cover if it is more than `easy_step` higher. The same
      two heights limit the cover that an obstacle in a ditch gives somebody above it, by how far
      it sticks out.

    Movement, where the ground adds to every cost and a link has a cost of its own:

    - `step_cost` and `diagonal_cost` are what a step to the next tile costs.
    - `vault_cost` takes the place of `step_cost` when something is in the way that people can
      cross, or when the two tiles meet at heights more than `easy_step` apart.
    - `easy_step` is the most that two surfaces can be apart where they meet and still count as
      level.
    - `highest_step` is the most that they can be apart. Nobody gets across a higher step.

    Sight:

    - `eye_height` is how far above the middle of their tile everybody's eyes are.
    - `lean_height` is how far up something has to block sight for people to lean around it.
    - `glass_height` is how far up a wall that is all glass reaches.

    Grenades, explosions and buildings that collapse:

    - `throw_height` is how high a grenade flies in an arc, counted from the higher one of the two
      tiles where it starts and lands.
    - `blast_height` limits an explosion. It reaches only tiles that are less than this much higher
      or lower than the one it is on, whatever level they are on.
    - `fall_damage` is what somebody loses in a fall from `fall_height`. Other falls cost more or
      less in proportion, and that damage is rounded down.
    - `collapse_damage` is what somebody loses when a floor or a roof comes down on them.
    - `rubble_height`, `rubble_hp` and `rubble_toughness` describe the rubble that is left. They
      mean the same as `height`, `hp` and `toughness` of any other obstacle.
    """

    version: int

    actions_per_turn: int

    close_range: int
    height_bonus: int
    bonus_height: int
    reaction_percent: int
    lowest_chance: int
    highest_chance: int

    flank_critical_bonus: int
    critical_damage: int

    low_cover: int
    high_cover: int
    cliff_height: int

    step_cost: int
    diagonal_cost: int
    vault_cost: int
    easy_step: int
    highest_step: int

    eye_height: int
    lean_height: int
    glass_height: int

    throw_height: int
    blast_height: int
    fall_damage: int
    fall_height: int
    collapse_damage: int
    rubble_height: int
    rubble_hp: int
    rubble_toughness: int


RULES = Rules(
    version=3,
    actions_per_turn=2,
    close_range=5,
    height_bonus=20,
    bonus_height=STOREY,
    reaction_percent=70,
    lowest_chance=5,
    highest_chance=95,
    flank_critical_bonus=50,
    critical_damage=2,
    low_cover=LOW_COVER,
    high_cover=HIGH_COVER,
    cliff_height=HIGH,
    step_cost=2,
    diagonal_cost=3,
    vault_cost=3,
    easy_step=2,
    highest_step=LOW,
    eye_height=6,
    lean_height=HIGH,
    glass_height=HIGH,
    # A hand grenade really flies about this high. It gets over a house with one floor that is up to
    # 6 tiles deep, or 4 with a low wall around its roof. With two floors, it is up to 2 deep.
    throw_height=3 * STOREY,
    blast_height=STOREY,
    fall_damage=2,
    fall_height=STOREY,
    collapse_damage=3,
    rubble_height=LOW,
    rubble_hp=6,
    # As tough as a plain wall.
    rubble_toughness=EXPLOSIONS,
)

# Everything else has to be at least 1.
_MAY_BE_ZERO = {
    "close_range",
    "height_bonus",
    "reaction_percent",
    "lowest_chance",
    "flank_critical_bonus",
    "critical_damage",
    "easy_step",
    "fall_damage",
    "collapse_damage",
    "rubble_toughness",
}

# The limits are far beyond any battle we want, and both sim engines share them. This one is the
# largest number that fits into 32 bits without a sign.
LARGEST_NUMBER = (1 << 32) - 1
HIGHEST_COST = 1_000
HIGHEST_CHANCE = 1_000
HIGHEST_HP = 1_000_000
GREATEST_HEIGHT = 10_000

# The most that each number may be. Those that are not in here are heights.
_MOST = {
    "version": LARGEST_NUMBER,
    "actions_per_turn": HIGHEST_COST,
    "close_range": HIGHEST_CHANCE,
    "height_bonus": HIGHEST_CHANCE,
    "reaction_percent": 100,
    "lowest_chance": 100,
    "highest_chance": 100,
    "flank_critical_bonus": HIGHEST_CHANCE,
    "critical_damage": HIGHEST_HP,
    "low_cover": HIGHEST_CHANCE,
    "high_cover": HIGHEST_CHANCE,
    "step_cost": HIGHEST_COST,
    "diagonal_cost": HIGHEST_COST,
    "vault_cost": HIGHEST_COST,
    "fall_damage": HIGHEST_CHANCE,
    "collapse_damage": HIGHEST_HP,
    "rubble_hp": HIGHEST_HP,
    "rubble_toughness": UNBREAKABLE,
}


def check_rules(rules: Rules) -> None:
    values: dict[str, int] = asdict(rules)
    for name, value in values.items():
        if value < (0 if name in _MAY_BE_ZERO else 1):
            raise ValueError(f"The rules cannot have a {name} of {value}.")
    in_order = (
        ("lowest_chance", "highest_chance"),
        ("low_cover", "high_cover"),
        ("easy_step", "highest_step"),
        ("easy_step", "cliff_height"),
        ("eye_height", "throw_height"),
    )
    for low, high in in_order:
        if values[low] > values[high]:
            raise ValueError(f"The rules cannot have a {low} above the {high}.")
    for name, value in values.items():
        most = _MOST.get(name, GREATEST_HEIGHT)
        if value > most:
            raise ValueError(f"The rules cannot have a {name} above {most}.")
