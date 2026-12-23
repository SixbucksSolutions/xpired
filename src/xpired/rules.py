"""The set of rules that a battle starts with.

A battle saves the whole set beside its map and its units, and keeps it until the end. A new
version of the game can then change the rules for new battles only. What belongs to one weapon,
grenade, unit, obstacle, link or kind of ground is saved there instead.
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

    - `actions_per_turn` is how many actions each unit gets. A move, a reload, a throw, and opening
      or closing a door from beside it need one action each. A throw ends the unit's turn.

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
      two heights limit the cover that an obstacle gives somebody in a ditch, by how far it sticks
      out.

    Movement, where the ground and links add costs of their own:

    - `step_cost` and `diagonal_cost` are what a step to the next tile costs.
    - `vault_cost` takes the place of `step_cost` when something is in the way that people can
      cross, or when the two tiles meet at heights more than `easy_step` apart.
    - `highest_step` is the most that they can be apart. Nobody gets across a higher step.

    Sight:

    - `eye_height` is how far above the ground everybody's eyes are.
    - `lean_height` is how far up something has to block sight for people to lean around it. They
      only lean to tiles that are an `easy_step` away.
    - `glass_height` is how far up a wall that is all glass reaches.

    Grenades, explosions and buildings that collapse:

    - `throw_height` is how high a grenade flies in an arc, counted from the higher one of the two
      tiles where it starts and lands.
    - `blast_height` limits an explosion. It reaches only tiles that are less than this much higher
      or lower than the one it is on, whatever level they are on.
    - `fall_damage` is what somebody loses for each `fall_height` of a fall, rounded down.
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


# What a new battle starts with.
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
    # Enough to get over a house with one floor that is 3 tiles deep and has a low wall around its
    # roof, or 5 deep without one. A house with two floors is 16 high, and an arc is lower than that
    # when it gets there, unless the house is only 1 tile deep.
    throw_height=2 * STOREY + 2,
    blast_height=STOREY,
    fall_damage=2,
    fall_height=STOREY,
    collapse_damage=3,
    rubble_height=LOW,
    # As tough as a plain wall.
    rubble_hp=6,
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


def check_rules(rules: Rules) -> None:
    """Raise a ValueError if a set of rules makes no sense."""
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
    for name, most in (
        ("highest_chance", 100),
        ("reaction_percent", 100),
        ("rubble_toughness", UNBREAKABLE),
    ):
        if values[name] > most:
            raise ValueError(f"The rules cannot have a {name} above {most}.")
