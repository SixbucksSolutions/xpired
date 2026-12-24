# The rules of a battle

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

Xpired has two sim engines, one in Python and one in Rust. When they disagree, this document decides which one
is wrong, and [ADR0003](adr/0003-python-engine-as-witness.md) says what to do then. Both MUST follow every
rule here, and a change to a rule MUST change this document too.

It says what the numbers do not. The numbers of a battle are described in
[`rules.py`](../src/xpired/rules.py), those of weapons and grenades in
[`events.py`](../src/xpired/events.py), and maps in [ADR0004](adr/0004-map-format.md). Players find an
easier version in [playing.md](playing.md). Names in `code` are fields that a battle saves, and values are
those of version 3 of the rules.

## Everywhere

- Rules MUST use whole numbers only.
- Distances between two tiles are compared as squares: `dx² + dy²` is at most the square of the limit. Only
  `blast` and `wall_blast` are squares already. Levels do not count. Only the chance to hit uses the distance
  itself, rounded down.
- Where several units or obstacles are affected, they go in the order of their IDs, across both teams. What the
  teams see is worked out for the soldiers first and then for the aliens.
- Positions are compared by X, then Y, then level. How high a tile is means how high its middle is.
- [ADR0008](adr/0008-secret-seeds-and-chacha20.md) says where random numbers come from. A roll from `low` to
  `high` takes one number of 32 bits, `n`, and is `low + (n × (high - low + 1) >> 32)`, also when both are equal.

## Turns

- The soldiers go first. A unit gets `actions_per_turn` actions when its team's turn starts.
- A move, a reload and using a door from beside it cost one action each. A shot, a throw and overwatch use up
  all that are left. A weapon says how many have to be left before it can fire.
- A reload fills the weapon. A full one cannot be reloaded.
- An order that is not allowed changes nothing.
- A battle ends when a team has nobody left. If both have nobody left, nobody wins. That is decided after
  everybody in a blast or in a falling building was hurt.
- When the aliens' turn number `max_turns` ends, buildings that are due fall first. If both teams are still there,
  nobody wins.

## Movement

- People walk to any of the eight tiles around them on the same level, or use a ladder or stairs. Nobody can
  stand on a tile that an obstacle is on, or whose ground is not passable.
- All steps of a move together cost at most the unit's `speed`.
- Of several cheapest paths to a tile, the one counts whose tile before it is the cheapest to get to, and then the
  first by position. So it goes for every step on the way.
- A diagonal step needs both tiles beside it to be ones people can stand on, and somebody may be there. None
  of the four edges around that corner may have an obstacle or a step higher than `easy_step`.
- Nobody gets across an edge with both an obstacle and a step higher than `easy_step`, not even through a door.
- The harder ground of the two tiles is added to the cost of a step.
- Walking through a closed door costs `vault_cost`, like climbing a low wall, and no action of its own. The
  door stays open.
- A path through somebody the team sees, friends included, is not allowed. Neither is one that comes back to where
  the unit started.
- Somebody the team did not see when the order was given ends the move there, and the action is gone. That has no
  event of its own, but a closed door on the way is tried first.
- Somebody who spots an enemy on the way keeps walking.

## Doors

- A door moves through the tile that `swings_into` names. It MUST NOT open or close while somebody other than
  its user is on that tile, or anything that keeps people off it.
- A unit beside a door can open or close it. This is not allowed when an obstacle or somebody in view of
  the team is in the way. An enemy who is only remembered does not count.
- If somebody unseen is in the way, trying costs the action, and both teams learn where the other one is.
- An open door blocks nothing, but it is still there. It can be closed or destroyed.

## Sight

A line runs between the eyes of two units. Eyes are `eye_height` above the middle of a tile. Sight MUST be
mutual.

- A sloping tile is `height + rise` high on the side it rises toward, `height` on the opposite side, and in
  between on the other two and in the middle.
- **Ground** blocks only where tiles meet, and never inside a tile. There it blocks a line that is lower than
  the higher one of them. Each is measured in the middle of the side where they meet, and that height goes for
  the whole side, up to its corners.
- **Floors** above the ground are thin. A line is blocked when it goes through one, and also when it goes
  through exactly where two surfaces of the same height meet.
- A line that goes exactly through the point where a **slope** meets another surface is blocked when it is
  above one of them and below the other. That goes for the ground too.
- **Obstacles** block a line from their foot up to their top. A line that touches the top exactly gets past,
  and one that touches the foot does not.
  - One on an edge stands on the higher of the two surfaces of its level.
  - One on tiles stands on those tiles, so a log in a ditch does not stick out of it. It blocks only at its outer
    sides: it has no lid, and nothing inside it blocks. At each side it reaches up to its `height` above its own
    tile's surface there. Above the ground level, it blocks only from the higher of the two surfaces at that
    side.
  - Beside a hole in a floor, such as the one above some stairs, there may be no surface on either side.
    Then the obstacle stands at the height of the nearest tile of its level that does not slope, counted from
    the tile south or east of the edge. Of equally near ones, the first position counts. If the level has no
    such tile, the obstacle blocks nothing.
- A line through a corner needs one of the two ways around it to be open. Each way crosses two edges: one out of
  the tile, and one into the diagonal tile.
- A unit sees as far as its `sight`, counted from its own tile to the tile itself, also when somebody leans. A
  tile is in view when somebody on it would be, even by leaning out from there.
- Units at the two ends of a ladder or stairs always see each other, even over the low wall around a roof.
  Otherwise two enemies could block each other there without either one knowing why.

### Leaning

Somebody beside something high can lean out and look around it. All of this has to be true:

- What stands on that side of the tile sticks up at least `lean_height` above the higher of the two surfaces
  there. A cliff does not count.
- The tile to lean into is beside the unit, along the obstacle, on the same level.
- Nothing is on the edge between the two tiles, not even a wire fence. An open door is fine.
- The two tiles meet within `easy_step`, and people can stand on the second one. Somebody may be there.

Only one of the two ends of a line leans, never both.

## Shots

- A unit can fire at an enemy its team sees, if there is an open line. The enemy has to be within the unit's
  own `sight` or its weapon's `reach`.
- Several lines can be open. The shooter takes the one that leaves the target the least cover, and the
  first of those that are equally good:
  1. The line between the two tiles comes first. Then the unit on the first tile by position leans out,
     whichever of the two it is, and then the other one.
  2. A unit goes through the high obstacles around it in the order north, east, south, west. Around one in
     the north it leans west, then east. In the east it is south, then north. In the south it is east, then
     west, and in the west it is north, then south.
- Distance and height count from the tile where the shooter stands. Cover counts from the tile where the line
  starts, which can be the one the shooter leans into.
- The chance that a player is offered, the one a bot expects and the one a shot has MUST come from the same
  function. Shots on overwatch use it too.

### Cover

- Cover is what stands around the target's own tile, even if the target leans out, and only on the sides that
  face the shooter. North does if the line starts farther north than the target's own tile, and so on for each
  side. The best one counts, and the first of equally good ones in the order north, east, south, west.
- On one side, the best cover counts too. Of equally good ones, the ground comes first, then what stands on tiles,
  then what is on the edge, and then the lowest ID.
- When the tile next to the target is lower by more than `easy_step`, something that stands on it protects
  only with the part that sticks out. That gives at most high cover from `cliff_height` on, at most low cover
  above `easy_step`, and otherwise none. It never gives more than its own `cover`.

### Rolls and damage

1. A roll from 1 to 100 that is at most the chance hits.
2. If it is higher, but at most the chance plus the target's cover, the cover stops the shot. Otherwise it is a
   miss.
3. A hit rolls again for a critical one, even if the chance is 0. A shot on overwatch never does.
4. A hit rolls for its damage.

- Cover that stops a shot takes the weapon's `cover_damage`. A weapon that `tears` damages the cover with
  every shot. The ground takes no damage.
- A shot damages only what can be broken by anything, such as a crate, a hedge or a paper wall. What takes an
  explosion to break, such as a plain wall or the wall below a window, does not notice it. Vehicles can be
  destroyed, and that is part of the fun.
- Firing tells the other team where the shooter is, and bots remember it. A person sees the line of the shot
  while it plays, and no marker stays on the map. That is on purpose: aliens see farther than soldiers, and a shot
  from the dark should stay frightening (Terry, December 24, 2026). Throwing a grenade tells nothing.

### Glass walls

- A glass wall reaches from the surface it stands on to `glass_height` above it, that height not included. It
  breaks when a shot goes through it there, whatever comes of the shot. Windows do not.
- At a corner, a shot takes a way around that is open and has no glass wall on it. If there is none, every
  glass wall on the open ways breaks.

### Overwatch

- Whoever has a shot loaded and enough actions to fire can go on overwatch instead. It lasts for one shot, or
  until the next turn of the unit's team starts.
- After every step of an enemy, everybody on overwatch who could shoot at them does, one after the other. They
  also do when an enemy opens a door on the way, before the step through it. Using a door from beside it,
  throwing and falling do not set it off.

## Grenades

- A grenade can be aimed at every tile within its `reach` that the team sees right now, also one where nobody
  can stand. It explodes exactly there, and its damage is certain.
- It needs an open way. That is any line of sight between the thrower and that tile, even one that needs
  leaning, or an arc from the tile where the thrower stands.
- An arc goes in a straight line from the thrower's eyes up to a point above the middle of the way, and in
  another straight line from there down to eye height above the target. That point is `throw_height` above the
  higher of the two tiles. Whatever blocks a line of sight blocks an arc too, and so does a ceiling.
- Glass walls on the way break before the grenade explodes, by the same rules as for a shot. The grenade takes
  the first way without one, or the first one of all when there is one on each. The lines of sight come
  first, in the order above, and the arc comes last.
- Everybody knows the whole map, so the reason for refusing a throw gives nothing away.

With today's numbers, an arc gets over a house with one floor that is up to 6 tiles deep, or 4 with a low
wall around its roof. It gets over two floors only if the house is up to 2 deep, or 1 with a low wall around its
roof.

### Explosions

1. **Obstacles** take their damage if they touch a tile within `wall_blast`: they stand on that tile, on one
   of its four edges, or on the tile right beside it. All of them are chosen before the first one breaks. The
   tile has to be less than `blast_height` higher or lower than the middle. One on another level counts only
   if there is a line of sight to it, and leaning is allowed for that. A wall in front of an obstacle on the
   same level does not protect it.
2. **People** within `blast` are hurt. The height of their tile decides whether they are in reach, by the same
   `blast_height`, and its level does not matter.

What still stands after the first step protects people. The line from eye height above the middle of the blast
to somebody's eyes decides. If it is blocked, that person is safe. Nobody leans for this, and a ladder does
not help. A low wall on level ground does not block it. A wall that this blast destroys protects nobody, and
whoever is in the middle is always hurt.

A bot expects the same for the people its team knows about, and so does the preview that a player sees.

## Buildings that collapse

- The map lists the supports of each building, and says how many it `needs`. It is about to collapse when
  fewer are left. The map generator takes what only an explosion breaks on the ground floor: walls, also low
  ones, windows, and whatever stands on a tile and is as high as a wall, such as a pillar. Doors and iron bars
  never count. It sets `needs` to half of them, rounded up, or to 0 if there are fewer than 4.
- Both teams are told. It falls at the end of the next turn of the team that did not cause it. If that team is
  moving already, it falls at the end of this turn. That takes a support that a shot on overwatch can break, and
  the map generator makes none.
- Several buildings fall in the order of the map's list. When one falls:
  1. Its upper floors, ladders and stairs go, and its other obstacles too. Supports that still stood turn
     into rubble.
  2. Everybody upstairs lands on the next surface below, or on the nearest free tile there, or else on a
     lower level. Of equally near tiles, the first position counts.
  3. Everybody looks around.
  4. Whoever fell loses `fall_damage` times the height of the fall, divided by `fall_height` and rounded
     down.
  5. Whoever had another floor or the roof of that building above them loses `collapse_damage`. People
     upstairs can lose both.
- The unit whose damage left too few supports has caused all of this.

## What a team knows

- Everybody knows the map at the start, and learns of every obstacle that breaks, every door that moves and
  every building that falls.
- A team sees what at least one of its units sees now. It remembers where it last knew of an enemy, until it
  sees that tile without them, or until that enemy dies. If a building falls with that tile, the memory moves
  to where somebody would land who is alone there.
- An enemy who is watched while taking a step is known to be on the new tile, even if that is out of sight.
- A soldier who dies in the blast that opens a wall still tells the squad what is behind it.
- Everybody notices every shot and every explosion, but a team is told who did it only if it sees them. What
  happens to an enemy out of view goes unnoticed. The function that decides this is `_as_known_to` in
  [`battle.py`](../src/xpired/battle.py), and in Rust it is in [`senses.rs`](../engine/src/battle/senses.rs).

## The order of events

Both sim engines MUST report the same events in the same order.

- **What a team sees:** the change in tiles, and then the enemies that it spotted or lost, by ID. The soldiers
  come before the aliens. This follows every step, every door that moves, every time that something breaks,
  and the end of an attack that hurt somebody.
- **Damage to obstacles:** every one that was damaged. If one broke, what the teams see now, and then
  buildings that are about to collapse.
- **A shot:** the shot, where the shooter is, broken glass, damaged cover, damage to the target.
- **A grenade:** broken glass, the explosion, the other damaged obstacles, and then who is hurt. The explosion
  lists the tiles where it hurts people, by position, but only those with passable ground.
- **A blocked door:** that it is blocked, where its user is, and where the other one is.
- **A building that falls:** the building, what the teams see now, the fall and the damage of each person, and
  then who was hit from above.
- Glass breaks in the order in which it is reached, and then by ID. Each pane reports the health of the
  strongest one as its damage.

## Maps

The map generator throws a map away and makes another one from the same dice, unless all of this is true:

- Every soldier starts at least 13 tiles from every alien, so that nobody sees an enemy before the first move.
- Every tile that people can stand on can be reached.
- The cheapest way from the middle of one squad to the middle of the other costs at most twice as much as a
  straight walk over open ground.
- From every tile of that way, a tile with cover on some side is at most 6 movement points away.

How it lays out land and buildings is no rule, and it can change at any time. Both sim engines still have to
make the same map, so they roll the dice for the same questions in the same order. The comments in
[`terrain.rs`](../engine/src/terrain.rs) and [`terrain.py`](../src/xpired/terrain.py) describe it.

## Bots

How a bot chooses is no rule, and it can change at any time. Both sim engines still have to choose the same,
ties included. The comments in [`bots.rs`](../engine/src/bots.rs) describe it best.

## Where both sim engines are wrong

- When a wall on the ground level that has no ground on either side is destroyed, its edge still blocks sight as
  if ground were there. `tests/slow_sight.py` has it right. While such a wall still stands, it blocks below its
  foot too, for the same reason, and there `slow_sight.py` follows the sim engines. None of 1,500 generated maps
  has such a wall.
- The preview of a grenade, and what a bot expects, leave out that a glass wall breaks on the way. Without the
  glass, somebody at the target could lean out, so the explosion can damage an obstacle on another level that the
  preview does not count. Then it can also hurt somebody whom the preview shows as safe. This never came up in 17
  million throws on 34,000 generated maps.

## Decided, but not built yet

- Whatever still stands after an explosion will protect the obstacles behind it too, and not only people
  (#87). Until then, the rule above holds in both sim engines.
