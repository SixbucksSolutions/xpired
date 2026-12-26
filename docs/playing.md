# How to play

You command four soldiers against five aliens. Whoever is left standing wins. After turn 20 the battle is
over, and nobody wins.

[The README](../README.md#play) says how to start the game. This is what to know once it runs.

## Your turn

Each soldier has two actions a turn. A move, a reload and opening or closing a door take one. **Firing,
throwing a grenade and going on overwatch end the soldier's turn**, so move first.

- **Move:** click a tile with a blue frame.
- **Fire:** above each alien that the soldier can shoot is the chance to hit. Click the alien. The sniper rifle needs both
  actions, so its soldier cannot move and fire in the same turn.
- **Overwatch:** the soldier fires once at the next alien that moves in view, with a lower chance than usual.

Soldiers see 9 tiles and aliens see 11, unless something stands in the way. Everything out of sight is dark.

The white ring is around the soldier who gets your orders. A bar on the ground beside somebody, in the color of their team, shows that they have cover on
that side. The higher it is, the more it takes off the chance to hit them. The dead lie on the ground and are dim.

An empty shape with a red line, and "was here" above it, is where your squad last saw an alien. It may be somewhere else by now.

## Keys

At the bottom of the window is a button for everything that you can do now, with its key.

| Key | What it does |
| --- | --- |
| Left mouse button | Choose a soldier, walk to a tile with a blue frame, shoot at an alien, or open and close a door |
| Tab | Next soldier |
| G | Aim a grenade with the mouse, or put it away. A click throws it |
| O | Go on overwatch |
| R | Reload |
| Enter | End the turn |
| Y and N | Yes and no, when the game asks something |
| W, A, S and D | Move the camera |
| Q and E | Turn the camera |
| Z and X | Look from higher or lower |
| Mouse wheel | Zoom |
| F | Show the roofs, or hide everything above the floor of your soldier |
| Page Up and Page Down | Show one floor more, or one less |
| J | Show again what happened last |
| Space | Skip to the end of what is being shown |
| N | New battle, when the game does not ask anything |
| L | Load the last save |
| Esc | Back, while the game asks something or you aim a grenade. Otherwise, quit. The battle is saved after every order |

## Weapons

Every soldier carries a different weapon, with three or four shots before it needs a reload.

| Weapon | Best at | Drawback |
| --- | --- | --- |
| Rifle | Shooting at anything the soldier sees, even after a move | Does the least damage |
| Shotgun | Finishing an alien up close | Rarely hits from far away |
| Sniper rifle | Hitting what a teammate sees, up to 18 tiles away | Needs both actions, and is poor up close |
| Autocannon | Breaking cover, even with a miss | Less accurate than the others |

Soldiers have 5 health and aliens 4. Get to the side of an enemy: without cover between you, a hit is much more
likely to be a critical one, which takes 2 more health.

## Cover

Low cover makes you harder to hit, and high cover much harder. It helps only against shots from its own side.
The chance above an alien counts its cover already, and says how much that takes off, or that the alien is flanked.

You cannot shoot at cover itself. A shot at somebody behind it damages it when the cover stops the shot, or
every time with the autocannon.

Bullets get through a crate, a car, a hedge or a paper wall in the end. It takes an explosion to bring down a
solid wall, and nothing breaks a boulder. Glass walls protect nobody, and any shot through one breaks it and
opens a way in.

## Doors

A closed door hides what is behind it, unless its top half is glass. Walking through one opens it, and it
stays open. A soldier beside a door can also open or close it for one action, to look inside first or to shut
it behind the squad.

Every door swings to one side. It is stuck while somebody or something
stands there. That can be an enemy you have not seen. Then the soldier finds out by trying, which takes an
action and tells both squads that somebody is there.

## Grenades

Each soldier has one, and throws it up to 7 tiles. It can land wherever somebody in the squad can see, as long
as it has a way to get there. It flies past a corner that the soldier can lean around, or over a wall or a low
house, but not through a wall or a ceiling. A glass wall in the way breaks.

The explosion breaks walls first. After that, a high wall or a floor that still stands protects whoever is
behind it. A low wall does not.

While you aim, a yellow frame is on every tile where people would be hurt once the walls have broken. The text at the top
names everybody you can see there, your own soldiers too, and every building that would be about to collapse. When your
own people are in such a building, the game asks before it throws.

## Buildings that come down

The solid walls, windows and pillars on the ground floor carry a building, inside and outside. Blow away more
than half of them, and it is about to collapse. Both teams are told. The building gets
yellow stripes, yellow bars around it, and a text that says when it comes down.

It does not fall at once. The team that did not cause this gets one more turn, and the building comes down at the
end of it. Everybody who is still in there or on the roof dies, however healthy they are. So get your own people out
too. Walls that were left become rubble that people can climb over and hide behind. A few light
buildings, such as a tea house with paper walls, never collapse.

## Floors and heights

Some buildings have two or three floors. You can see, shoot and throw grenades up and down the stairs, but not
through the floor beside them. The game hides the floors above the soldier who gets your orders. F shows the roofs, and
Page Up and Page Down go floor by floor. Whoever is on a hidden floor stays in view, on a pole, and the floor is beside the
name. Stairs or a ladder lead up to a flat roof. Nobody can stand on a steep roof or on a tent.

The ground has heights too. The rim of a ditch is low cover, but only on the sides where the ground is higher:
somebody who shoots along the ditch hits you in the open. The foot of a cliff is high cover. Soldiers climb a
small step like a low wall, but need a slope or a ladder to get up a cliff. A shot from at least one floor
above its target hits more often.

## Saves

- **Every order is saved** as you give it, so you can quit at any time. When you start the game again, your last battle goes
  on, or a new one begins if that one is over.
- **L** loads the last save, and **N** begins a new battle on another map.
- The saves are in `unreal/Saved/played`, one folder for each battle. The game has no list of them yet, and you cannot go back
  to an earlier turn yet.

## Where you fight

Every building is designed by hand, and the land around it is random. So the same farmhouse may stand by a creek
in one battle and in the woods in the next.

| Place | What a fight there is like |
| --- | --- |
| Farm | Stone walls, hedges and trees, and sometimes a stream with only a few crossings |
| Town | Shops and homes along straight streets, with parked cars for cover |
| Industrial park | Lanes between containers and warehouses with few windows |
| Alaskan antenna field | Long lanes between the masts, and dense spruce forest around them |
| Andean village | Low stone walls everywhere, so whoever attacks always has one more to climb |
| Antarctic station | Open snow without cover, and warm buildings with two or three doors |
| Australian outback | Fences to climb around the sheds, and bare red dirt between them |
| Chinese courtyard lanes | High blank walls, so a court stays a secret until a squad is inside it |
| Desert highway | Motels and diners along the road, and open desert between them |
| Desert test range | Huge hangars, canvas that tears open, and a cold laboratory with four ways in |
| Dutch polder | Canals stop feet but not bullets, so bridges and locks decide the fight |
| East African savanna | Cover comes in islands of rocks and trees, with long dashes between them |
| Greek island village | Few small windows, so squads use doors, passages and the flat roofs |
| Honolulu neighborhood | Wooden houses, open carports and low walls of lava rock |
| Italian lagoon city | Canals nobody can walk, and small bridges everybody wants to hold |
| Japanese old town | Paper walls that hide a squad until the first hit |
| Moroccan old city | Thick mud walls and short views, with flat roofs that look down into the courts |
| Secret submarine base | A black channel through the rock, crossed on bridges or over the submarine |
| Singapore housing estate | Open ground floors under the buildings, and canals under the streets |
| Thai river village | Wooden houses on posts, reached by narrow boardwalks over the water |

The exact rules are in [rules.md](rules.md).
