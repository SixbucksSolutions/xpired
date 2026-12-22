"""Every weapon in the game. Each one should be the best choice in some situation.

The numbers start from what works in the XCOM games, scaled to our shorter sight. The
autocannon's lower aim is our own, because without it nobody would carry a rifle.
"""

from xpired.events import Grenade, Weapon

# Good at any range, and still accurate after a move.
RIFLE = Weapon(
    name="Rifle",
    aim=0,
    near=6,
    far=0,
    damage_low=2,
    damage_high=4,
    critical=10,
    clip=4,
    actions=1,
    reach=0,
    cover_damage=2,
    tears=False,
)

# Deadly up close and nearly useless across a field.
SHOTGUN = Weapon(
    name="Shotgun",
    aim=0,
    near=8,
    far=10,
    damage_low=3,
    damage_high=5,
    critical=20,
    clip=3,
    actions=1,
    reach=0,
    cover_damage=4,
    tears=False,
)

# Hits whatever the squad can see, but only from a unit that has not moved.
SNIPER_RIFLE = Weapon(
    name="Sniper rifle",
    aim=10,
    near=-4,
    far=0,
    damage_low=3,
    damage_high=5,
    critical=25,
    clip=3,
    actions=2,
    reach=18,
    cover_damage=3,
    tears=False,
)

# Hits hard but not often. Even a miss tears down most cover for whoever fires next.
AUTOCANNON = Weapon(
    name="Autocannon",
    aim=-15,
    near=6,
    far=0,
    damage_low=3,
    damage_high=5,
    critical=0,
    clip=3,
    actions=1,
    reach=0,
    cover_damage=6,
    tears=True,
)

# What the Lurkers carry.
SHARD_GUN = Weapon(
    name="Shard gun",
    aim=0,
    near=6,
    far=0,
    damage_low=2,
    damage_high=4,
    critical=10,
    clip=3,
    actions=1,
    reach=0,
    cover_damage=3,
    tears=False,
)

FRAG = Grenade(name="frag grenade", reach=7, blast=4, damage=3, wall_blast=2, wall_damage=8)
