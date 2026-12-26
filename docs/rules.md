# The rules of a battle

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

Xpired has two sim engines, one in Python and one in Rust, which play the same battles to check each other. When they
disagree, this document decides which one is wrong, and [ADR0003](adr/0003-python-engine-as-witness.md) says what to do
then. Both MUST follow every rule here, and a change to a rule MUST change this document too.

**How to read it.** It is exact, because two programs have to come to the same result from it. So it is not a text to read
in one go. Read [How to play](playing.md) first, which has the easy version. Then read [Words](#words) and [Numbers](#numbers) here, and look
up the rest when you need it.

- Names in `code` are numbers or fields that a battle saves. "Numbers" has their values today.
- **Examples and drawings** help to understand a rule. They add nothing to it. If one seems to say something else than the
  rule, the rule counts, and the example has to be corrected.

## Words

[The glossary](glossary.md) explains the words. For these rules, you need the ones [in a battle](glossary.md#in-a-battle) and
[on the map](glossary.md#on-the-map). The most important ones:

- A **tile** is one square of the map, and an [**edge**](glossary.md#edge) is the side that two tiles share. Walls stand on edges.
- The [**level**](glossary.md#level) of a tile says which floor it belongs to, and not how high it is. Its
  [**height**](glossary.md#height) says that.
- **X grows to the east and Y to the south.** So north is where Y is smaller.
- Everything here about **ladders** goes for stairs too, where nothing else is said.
- The **ID** of a unit or an obstacle is a number that never changes.

[ADR0004](adr/0004-map-format.md) describes maps, with an example.

## Numbers

All heights are on one scale, on which a storey of a building is 8. These are the values of version 4 of the rules. A battle
saves its own, and the rules MUST use those. [`rules.py`](../src/xpired/rules.py) has all of them.

| Number | Today | What it is |
| --- | --- | --- |
| `max_turns` | 20 | After this many turns the battle is over. It is saved beside the rules. |
| `actions_per_turn` | 2 | Actions that a unit gets in each turn |
| `step_cost` | 2 | What a step to the north, east, south or west costs |
| `diagonal_cost` | 3 | What a diagonal step costs |
| `vault_cost` | 3 | What a step costs that climbs over something, or up or down a little |
| `easy_step` | 2 | Two surfaces that meet at most this far apart count as level for walking, leaning and cover, but not for sight. |
| `highest_step` | 4 | Nobody climbs higher than this without a ladder. |
| `eye_height` | 6 | How high eyes are above the middle of a tile |
| `lean_height` | 8 | How high something has to be for people to lean around it |
| `glass_height` | 8 | How far up a glass wall reaches |
| `throw_height` | 24 | How high a grenade flies in an arc |
| `blast_height` | 8 | An explosion reaches only tiles that are less than this much higher or lower. |
| `low_cover`, `high_cover` | 20 and 40 | What cover from the ground takes off the chance to hit |
| `cliff_height` | 8 | From this height on, the ground gives high cover. |
| `close_range` | 5 | The distance at which a weapon gains and loses nothing |
| `bonus_height` | 8 | Whoever shoots from at least this much higher hits more often: |
| `height_bonus` | 20 | by this much. |
| `reaction_percent` | 70 | How much of the chance is left on overwatch |
| `lowest_chance`, `highest_chance` | 5 and 95 | No chance to hit is outside of these. |
| `flank_critical_bonus` | 50 | Is added to the chance of a critical hit on somebody who is flanked |
| `critical_damage` | 2 | What a critical hit adds to the damage |
| `rubble_height`, `rubble_hp`, `rubble_toughness` | 4, 6 and 1 | Rubble is as high as a low wall, has 6 health, and only explosions damage it. It gives low cover. People can climb over it where a wall was. Where a pillar was, it stands on the tile, and nobody can go there. |

Units and weapons have numbers of their own. [`events.py`](../src/xpired/events.py) describes them, and
[`scenario.py`](../src/xpired/scenario.py) and [`weapons.py`](../src/xpired/weapons.py) have the values. A soldier has 5
health (`hp`), an `aim` of 70, a `sight` of 9 tiles and a `speed` of 12. An alien has 4, 65, 11 and 14.

Obstacles have their own too. A **low** one, such as a hedge, a hay bale or the wall below a window, is 4 high and gives a cover of 20.
A **high** one, such as a wall or a crate, is 8 high and gives 40. [ADR0004](adr/0004-map-format.md) explains their fields.

## Everywhere

- Rules MUST use whole numbers only.
- Distances between two tiles are compared as squares: `dx² + dy²` is at most the square of the limit. Only
  `blast` and `wall_blast`, which say how far an explosion reaches, are squares already. Levels do not count. Only the
  chance to hit and [one check of the map generator](#maps) use the distance itself, rounded down. The nearest tile is the one with the smallest square.

  *Example: a soldier with a `sight` of 9 sees a tile that is 8 to the east and 4 to the south, because 8² + 4² = 80 is at
  most 9² = 81. This way, nobody needs the root of 80, which is not a whole number. Where a rule needs the distance itself, it is the largest
  whole number whose square is not above `dx² + dy²`. Here that is 8.*
- Where several units or obstacles are affected, they go in the order of their IDs, across both teams. What the
  teams see is worked out for the soldiers first and then for the aliens.
- Positions are compared by X, then Y, then level. So of (3, 9) and (4, 1), the first one is (3, 9).
- How high a tile is means how high its middle is. On a slope, that is halfway between its low and its high side. A slope
  always rises by an even number, so half of it is whole too.
- [ADR0008](adr/0008-secret-seeds-and-chacha20.md) says where random numbers come from. A roll from `low` to
  `high` takes one number of 32 bits, `n`, and is `low + (n × (high - low + 1) >> 32)`, also when both are equal.

  *Example: `>> 32` divides by 2³² and rounds down. So `n / 2³²` is a part between 0 and 1, and the roll is that part of all
  possible results. For a roll from 1 to 100, `n` = 0 gives 1, `n` = 2³¹ is just in the middle and gives 51, and the largest `n`
  gives 100. A roll from 2 to 2 always gives 2, and takes a number from the row all the same.*

## Turns

- The soldiers go first. A unit gets `actions_per_turn` actions when its team's turn starts.
- A move, a reload and using a door from beside it cost one action each. A shot, a throw and overwatch use up
  all that are left. A weapon says how many have to be left before it can fire: 2 for a sniper rifle, and 1 for all others.
  A throw needs 1, and a grenade.
- A reload fills the weapon. A full one cannot be reloaded.
- An order that is not allowed changes nothing.
- A battle ends when a team has nobody left. If both have nobody left, nobody wins. That is decided after
  everybody in a blast was hurt, and after everybody in a building that fell is dead.
- When the aliens' turn number `max_turns` ends, [buildings that are due](#buildings-that-collapse) fall first. If both teams are still there,
  nobody wins.

## Movement

- People walk to any of the eight tiles around them on the same level, or use a ladder or stairs. Nobody can
  stand on a tile that an obstacle is on, or whose ground is not passable.
- All steps of a move together cost at most the unit's `speed`. The path does not have to be the cheapest one.
- **What a step costs** depends on what is between the two tiles, and on how far apart their surfaces are where they meet:

  | Step to the north, east, south or west | Surfaces at most `easy_step` apart | More, up to `highest_step` | Even more |
  | --- | --- | --- | --- |
  | Nothing in between | `step_cost` | `vault_cost` | Not possible |
  | Something that people can cross, such as a low wall or a closed door | `vault_cost` | Not possible | Not possible |
  | Anything else, such as a high wall | Not possible | Not possible | Not possible |

  How far apart they are is measured in the middle of the side where they meet. A diagonal step costs `diagonal_cost`, and a ladder
  what the map says.
- The harder ground of the two tiles is added to the cost of a step, also on a ladder. Mud and deep snow add 1, and all other ground
  adds 0.
- Of several cheapest paths to a tile, the one counts whose tile before it is the cheapest to get to, and then the
  first by position. So it goes for every step on the way. This matters when a player or a bot names only where to go.

  *Example: from (0, 0) to (1, 2) on open ground, two paths cost 5. One goes to (0, 1) for 2 and then diagonally for 3. The
  other goes to (1, 1) for 3 and then straight for 2. The tile before the last is cheaper in the first one, 2 against 3. So
  the path goes through (0, 1).*

  This rule needs steps that cost something. A ladder that costs 0 breaks it, and none of our maps has one (#0098).
- A diagonal step needs both tiles beside it to be ones people can stand on, and somebody may be there. None
  of the four edges around that corner may have an obstacle or a step higher than `easy_step`. An open door is no obstacle
  here, because it [blocks nothing](#doors).

  ```text
  +-----+-----+
  |  A  1  p  |     From A to B, the way goes through the corner in the middle.
  +--3--+--2--+     p and q are the two tiles beside it, and
  |  q  4  B  |     1, 2, 3 and 4 the four edges around that corner.
  +-----+-----+
  ```

- Nobody gets across an edge with both an obstacle and a step higher than `easy_step`, not even through a door.
  Once the door is open, only the step is left.
- Walking through a closed door costs `vault_cost`, like climbing a low wall, and no action of its own. The
  door stays open.
- A path through somebody the team sees, friends included, is not allowed. Neither is one that comes back to where
  the unit started.
- Somebody the team did not see when the order was given ends the move there, and the action is gone. That has no
  event of its own, but a closed door on the way is tried first. So if somebody unseen stands right behind a door, the door
  opens and stays open, and then the unit does not go through. If the door cannot open because of them, both teams learn
  about each other, [as with any door](#doors), and the move ends. Either way, the steps before that are done. Without a door, nobody
  learns anything: the walker just stops.
- Somebody who spots an enemy on the way keeps walking.

## Doors

- A door moves through the tile that `swings_into` names. It MUST NOT open or close while somebody other than
  its user is on that tile, or anything that keeps people off it.
- A unit beside a door can open or close it. This is not allowed when an obstacle or somebody in view of
  the team is in the way. An enemy who is only remembered does not count.
- If somebody unseen is in the way, trying costs the action, and both teams learn where the other one is, unless they see them
  already. They remember it.
- An open door blocks nothing, but it is still there. It can be closed or destroyed. While it is open, it gives no cover, and nobody can
  lean around it.
- Somebody who walks through a closed door needs the same room. The door swings either through the tile where they stand, which is no
  problem, or through the tile where they are going. If somebody in view or an obstacle is on that one, there is no path anyway.

## Sight

A line runs between the eyes of two units. Eyes are `eye_height` above the middle of a tile. Sight MUST be
mutual: the line from A to B is open exactly when the one from B to A is. How far a unit sees is another question. Aliens see
farther than soldiers, so an alien can see a soldier who does not see it.

**The usual case is simple.** On level ground, a line is 6 high all the way. It passes over a low wall, which is 4 high, and
not over a high one, which is 8. Everything below is about hills, floors and corners.

```text
height 8                        |
height 6     A - - - - - - - - -|              A does not see B, because the high wall is in the way.
height 4              |         |              The low wall alone would not be.
height 0     _________|_________|_____B____
```

The height of a line at some point is usually a fraction. It MUST NOT be rounded. "Exactly" in these rules means exactly.

- A sloping tile is `height + rise` high on the side it rises toward, `height` on the opposite side, and in
  between on the other two and in the middle.
- **Ground** blocks only where tiles meet, and never inside a tile. There it blocks a line that is lower than
  the higher one of them. Each is measured in the middle of the side where they meet, and that height goes for
  the whole side, up to its corners.

  *Example: a tile that is 0 high lies beside one that is 5 high. Where they meet, everything below 5 is blocked. A line that is
  exactly 5 high there gets past.*
- **Floors** above the ground are thin. A line is blocked when it goes through one, and also when it goes
  through exactly where two surfaces of the same height meet. One of the two can be the ground. At a corner, these are the tile that the
  line comes from and the one that it goes into. A line that only touches a floor, or runs along it at exactly its height, does not go
  through it.

  *Why: two tiles of a floor lie side by side, both 8 high. A line comes from below and gets to a height of 8 just where the
  two meet. So it does not go through the one, and not through the other. Without this rule, people could see each other through
  a crack that is not there. If only one of the two tiles has a floor, the line passes right along the end of it, and is not
  blocked.*
- A line that goes exactly through the point where a **slope** meets another surface is blocked when it is
  above one of them and below the other. That goes for the ground too. Right at that point, it touches both. What counts is where it
  is just before that point, over the first surface, and just after it, over the second one.

  *Why: it is the same crack, where the two surfaces are not equally steep.*
- **Obstacles** block a line from their foot up to their top. A line that touches the top exactly gets past,
  and one that touches the foot does not.
  The next three points say where its foot is:
  - One on an edge stands on the higher of the two surfaces of its level.
  - One on tiles stands on those tiles, so a log in a ditch does not stick out of it. It blocks only at its outer
    sides: it has no lid, and nothing inside it blocks. At each side it reaches up to its `height` above its own
    tile's surface there. Above the ground level, it blocks only from the higher of the two surfaces at that
    side.

    *Example: a truck on three tiles is like a box without a lid. Somebody on a roof can look down into it, and nothing
    between its own three tiles is in the way.*
  - Beside a hole in a floor, such as the one above some stairs, there may be no surface on either side.
    Then the obstacle stands at the height of the nearest tile of its level that does not slope, counted from
    the tile south or east of the edge. Of equally near ones, the first position counts. If the level has no
    such tile, the obstacle blocks nothing.

    *Example: a railing between two holes stands on the west side of the place (4, 2) on level 1. The nearest level tiles of that
    floor are (3, 1) and (5, 3), and both are equally far away. (3, 1) comes first by position. So the railing stands as high as
    (3, 1).*
- A line through a corner needs one of the two ways around it to be open. Each way crosses two edges: one out of
  the tile, and one into the diagonal tile. In [the drawing of a diagonal step](#movement), the ways from A to B are 1 and 2,
  and 3 and 4.
- A unit sees as far as its `sight`, counted from its own tile to the tile itself, also when somebody leans. A
  tile is in view when somebody on it would be, even by leaning out from there. So a team also sees an empty tile behind a
  corner, if somebody who stood on it could look around that corner.
- Units at the two ends of a ladder or stairs always see each other, even over the low wall around a roof.
  Otherwise two enemies could block each other there without either one knowing why. That counts as an open line, for shots and for
  throws too. When [an explosion](#explosions) hurts people, it does not count.

### Leaning

Somebody beside something high can lean out and look around it. Then the line starts from the middle of a tile beside them,
and the unit stays where it is.

```text
      west      east
    +------+------+
    |      |  E   |
    +------+======+      ===  A high wall, north of S
    |  L   |  S   |      S    A soldier, who cannot see E through the wall
    +------+------+      L    The tile to lean into: S looks past the end of the wall from there
```

All of this has to be true:

- What stands on that side of the tile sticks up at least `lean_height` above the higher of the two surfaces
  there. A cliff does not count.
- The tile to lean into is beside the unit, along the obstacle, on the same level. Along a wall in the north, that is the tile
  to the west or to the east.
- Nothing is on the edge between the two tiles, not even a wire fence. An open door is fine.
- The two tiles meet within `easy_step`, and people can stand on the second one. Somebody may be there.

The eyes are then `eye_height` above the middle of the tile that the unit leans into.

Only one of the two ends of a line leans, never both.

## Shots

- A unit can fire at an enemy its team sees, if there is an open line. The enemy has to be within the unit's
  own `sight` or its weapon's `reach`. One of the two is enough. So a soldier who sees 9 tiles can hit somebody 18 tiles away
  with a sniper rifle, if a teammate sees them.
- Several lines can be open. The shooter takes the one that leaves the target the least cover, and the
  first of those that are equally good:
  1. The line between the two tiles comes first. Then the unit on the first tile by position leans out,
     whichever of the two it is, and then the other one. This way, the lines have the same order whoever of them fires.
  2. A unit goes through the high obstacles around it in the order north, east, south, west. Around one in
     the north it leans west, then east. In the east it is south, then north. In the south it is east, then
     west, and in the west it is north, then south.
- Distance and height count from the tile where the shooter stands. Cover counts from the tile where the line
  starts, which can be the one the shooter leans into.
- The chance that a player is offered, the one a bot expects and the one a shot has MUST come from the same
  function. Shots on overwatch use it too.

### The chance to hit

It is worked out in this order:

1. Begin with the `aim` of the unit, and add the `aim` of its weapon.
2. Take off the [cover](#cover) of the target.
3. Add the weapon's `near` for each tile that the target is closer than `close_range`, or take off its `far` for each tile that
   it is farther away.
4. Add `height_bonus` if the shooter's tile is at least `bonus_height` higher than the target's.
5. On overwatch, only `reaction_percent` of that is left, rounded down.
6. If the result is below `lowest_chance` or above `highest_chance`, that limit counts instead.

*Example: a soldier with an aim of 70 fires a rifle, which has an `aim` of 0, a `near` of 6 and a `far` of 0. The target is 3
tiles away, behind a low wall that gives 20. That is 70 + 0 - 20 + 2 × 6 = 62. On overwatch, it is 62 × 70 / 100 = 43.4, so 43.*

### Cover

- Cover is what stands around the target's own tile, even if the target leans out, and only on the sides that
  face the shooter. North does if the line starts farther north than the target's own tile, and so on for each
  side. The best one counts, and the first of equally good ones in the order north, east, south, west.
- **An obstacle** on a side gives its `cover`. **The ground** gives cover too, when the tile on that side is higher:
  `low_cover` when it is more than `easy_step` higher, and `high_cover` from `cliff_height` on. That is the rim of a ditch, or
  the foot of a cliff. This is about tiles on the same level, measured where they meet. Where there is no tile, there is no cover from
  the ground.
- On one side, the best cover counts too. Of equally good ones, the ground comes first, then what stands on tiles,
  then what is on the edge, and then the lowest ID.
- When the tile next to the target is lower by more than `easy_step`, something that stands on it protects
  only with the part that sticks out. That gives at most high cover from `cliff_height` on, at most low cover
  above `easy_step`, and otherwise none. It never gives more than its own `cover`. A wall on the edge stands at the top, so all
  of it counts.

  *Example: the target stands beside a ditch that is 4 deep, and a container that is 8 high stands in there. It sticks out by 4.
  That is more than 2 and less than 8, so it gives low cover, although a container on level ground gives high cover. A hay bale,
  which is 4 high, does not stick out at all, and gives none.*
- Whoever has less than `low_cover` against a shot is **flanked**. That includes somebody behind a wire fence, which gives only 10.

### Rolls and damage

1. A roll from 1 to 100 that is at most the chance hits.
2. If it is higher, but at most the chance plus the target's cover, the cover stops the shot. Otherwise it is a
   miss.
3. A hit rolls again for a critical one, even if the chance of that is 0. A shot on overwatch never does. The chance is what the
   weapon has as `critical`, plus `flank_critical_bonus` when the target is flanked. A roll from 1 to 100 that is at most this
   chance is critical.
4. A hit rolls for its damage, from the weapon's `damage_low` to its `damage_high`. A critical one adds `critical_damage`.

*Example: the chance is 62, and the cover is 20. A roll of 1 to 62 hits. From 63 to 82, the cover stops the shot. 83 and more is a
miss. The idea is that the shot would have hit without that cover. That is not exact on overwatch or at the lowest and highest chance,
and there the rule counts, and not the idea. Say that the shot hits. A rifle has a `critical` of 10, and the target is
not flanked, so a second roll of up to 10 is critical. A third roll from 2 to 4 is the damage, and a critical hit adds 2.*

- Cover that stops a shot takes the weapon's `cover_damage`. A weapon that `tears`, such as the autocannon, damages the cover
  with every shot, also with one that hits. Only the one obstacle takes damage that gave the cover. The ground takes no damage.
- Apart from [glass walls](#glass-walls), a shot damages only what can be broken by anything, such as a crate, a hedge or a paper wall. What takes an
  explosion to break, such as a plain wall or the wall below a window, does not notice it. Vehicles can be
  destroyed by shots too, and that is part of the fun.
- Throwing a grenade does not tell where the thrower is. What a shot tells is in the next part.

### A shot from out of view

When a team sees the shooter, it is told everything about the shot. When it does not, it sees the shot only from where that
**comes into its view**. So it learns from which direction the shot came, and not how far away the shooter is, or who it is.
The rule is the same for both teams, and for persons and bots.

What the team is told as the start of the shot is the first of these tiles that it does not see now. They go from the target back to the
shooter:

1. The tiles that the line of the shot passes over, without the two at its ends. The line goes from tile to tile as it does for
   [sight](#sight). Exactly through a corner, it goes from one tile to the diagonal one. Where floors lie above each other, the
   tile is the highest one whose surface is not above the line. Both are compared at the side or the corner where the line leaves the
   tile on its way back to the shooter. Where there is no such tile, that place is left out.
2. The tile where the line starts. The shooter stands on it, or leans into it.
3. The tile where the shooter stands. The team never sees that one, or it would see the shooter.

```text
    x   0    1    2    3    4    5    6    7    8
        T    .    .    .    #    #    #    #    S       T    The target, who sees 3 tiles far
                            ^                           S    The shooter
                            The team is told this one   #    Out of view
```

*Example: in the drawing, the shot starts at x = 8, and the team of the target is told 4. If the shooter stood on 4, it would be told
4 too. So it cannot know which of the two it is.*

- **The third tile counts only when somebody leans.** How far a unit sees counts to the tile where somebody stands. So the tile
  that the shooter leans into can be near enough to be in view, and the shooter's own tile beside it too far away. The team is told
  the shooter's own tile then, because the shot came from there into view.
- A tile can be out of view although the ones behind it are in view, such as the bottom of a ditch. The first one from the target counts.
- The team remembers the shooter on the tile that it is told, and its bots may go there. The event `unit_revealed` has the same
  tile.
- **The chance to hit, the cover, whether the target was flanked, and the roll** are not told either. The chance depends on the
  distance. With enough shots, the rolls tell the chance. Cover and flanking depend on where the line starts, so they could
  show that the shooter is not on the tile that the team was told.
- Whether it hit, missed, was critical or was stopped by the cover is told, and also whether it was a shot on overwatch. So is every
  obstacle that breaks. Glass that breaks out of view shows that the shot came from behind it.
- A person sees the line of the shot from that tile on while it plays, and no marker stays on the map. That is on purpose: aliens
  see farther than soldiers, and a shot from the dark should stay frightening (Terry, December 24, 2026). "I want the
  team to know 'incoming fire from 11 o'clock but cannot see shooter'" (Terry, December 25, 2026).

### Glass walls

- A glass wall reaches from the surface it stands on to `glass_height` above it, that height not included. It
  breaks when a shot goes through it there, whatever comes of the shot. Windows do not.
- However much health it has and whatever its `toughness` is, one shot is enough. When a shot goes through several, all of them take as much damage as the
  strongest one needs.
- At a corner, a shot takes a way around that is open and has no glass wall on it. If there is none, every
  glass wall on the open ways breaks.

### Overwatch

- Whoever has a shot loaded and enough actions to fire can go on overwatch instead. It lasts for one shot, or
  until the next turn of the unit's team starts.
- After every step of an enemy, everybody on overwatch who could shoot at them does, one after the other. They
  also do when an enemy opens a door on the way, before the step through it. Using a door from beside it,
  and throwing do not set it off.
- They fire in the order of their IDs. Each of them looks again whether the shot is still possible, because the one before may have
  changed something. When the enemy is dead, nobody else fires.

## Grenades

- A grenade can be aimed at every tile within its `reach` that the team sees right now, also one where nobody
  can stand. It explodes exactly there, and its damage is certain: `damage` for each person, and `wall_damage` for each obstacle.
- It needs an open way. That is any line of sight between the thrower and that tile, even one that needs
  leaning, or an arc from the tile where the thrower stands.
- An arc goes in a straight line from the thrower's eyes up to a point above the middle of the way, and in
  another straight line from there down to eye height above the target. That point is `throw_height` above the
  higher of the two tiles. Whatever blocks a line of sight blocks an arc too, and so does a ceiling.

  ```text
  height 24                 /\
                          /    \          So it is no real arc, but two straight lines.
  height 16             /        \        Whole numbers are enough for that.
                      /    ____    \
  height 8          /     |    |     \    The box is a house with one floor.
  height 6         A      |    |      B
  height 0     ____|______|____|______|__
  ```

- Glass walls on the way break before the grenade explodes, by the same rules as for a shot. The grenade takes
  the first way without one, or the first one of all when there is one on each. The lines of sight come
  first, in the order above, and the arc comes last.
- Everybody knows the whole map, so the reason for refusing a throw gives nothing away. "Something solid is in the way" tells
  nobody anything about hidden enemies.

*Example: with today's numbers, an arc gets over a house with one floor that is up to 6 tiles deep, or 4 with a low
wall around its roof. It gets over two floors only if the house is up to 2 deep, or 1 with a low wall around its
roof.*

### Explosions

1. **Obstacles** take their damage if they touch a tile within `wall_blast`: they stand on that tile, on one
   of its four edges, or on the tile right beside it. Of something on several tiles, only the outer sides count. All of them are chosen before the first one breaks. The
   tile has to be less than `blast_height` higher or lower than the middle. One on another level counts only
   if there is a line of sight to it, and leaning is allowed for that. A wall in front of an obstacle on the
   same level does not protect it.

   Here, "the middle" is the tile where the grenade explodes, and "right beside" means to the north, east, south or west, on the
   same level. The height, the level and the line of sight are all about the tile within `wall_blast`, and not about the
   tile of the obstacle.

   *Example: a frag grenade has a `wall_blast` of 2, which are the nine tiles `o` around the middle, because 1² + 1² = 2. A crate
   on one of the tiles `x` is damaged too, because it touches an `o`. One in a corner is not.*

   ```text
   . x x x .
   x o o o x
   x o o o x
   x o o o x
   . x x x .
   ```

2. **People** within `blast` are hurt. The height of their tile decides whether they are in reach, by the same
   `blast_height`, and its level does not matter. For a frag grenade, `blast` is 4, so they are up to 2 tiles away.

What still stands after the first step protects people. The line from eye height above the middle of the blast
to somebody's eyes decides. If it is blocked, that person is safe. Nobody leans for this, and a ladder does
not make a way for this, although the people at its two ends see each other. (For the obstacles of step 1, both sim engines count a ladder
as a line of sight.) A low wall on level ground does not block it. A wall that this blast destroys protects nobody, and
whoever is in the middle is always hurt.

A bot expects the same for the people its team knows about, and so does the preview that a player sees. The preview also names the
buildings that this throw would bring to the point of [collapse](#buildings-that-collapse). All of them count the glass walls that the
grenade breaks on its way, which can be supports too. A building that is about to collapse already is not named again.

## Buildings that collapse

- The map lists the supports of each building, and says how many it `needs`. It is about to collapse when
  fewer are left. The map generator takes what only an explosion breaks on the ground floor: walls, also low
  ones, windows, and whatever stands on a tile and is as high as a wall, such as a pillar. Doors and iron bars
  never count. It sets `needs` to half of them, rounded up, or to 0 if there are fewer than 4.

  *Example: a hut has 13 supports, so it needs 7. A grenade destroys 6 of them, and 7 are left, which is just enough. After one
  more, it is about to collapse.*
- Both teams are told. It falls at the end of the next turn of the team that did not cause it. If that team is
  moving already, it falls at the end of this turn. That takes a support that a shot on overwatch can break, and
  the map generator makes none. So on our maps, this never happens.
- Several buildings fall in the order of the map's list. When one falls:
  1. Its upper floors and its links go, which are ladders and the way from the stairs to the next floor. The lowest stairs stay as slopes.
     Its other obstacles go too. Supports that still stood turn
     into rubble. The map lists what belongs to each building.
  2. Everybody who is on one of its tiles dies, whatever their health is: on the ground floor, on any floor above it and on the roof. They
     die one after the other, by their IDs. Each of them loses all the health that they have left. Whoever stands right beside the building
     is fine.
  3. Each team forgets every enemy whom it last knew on one of those tiles, [also one who has left long ago](#what-a-team-knows).
  4. Everybody looks around. That comes after the deaths, so the dead do not tell their team what the collapse opened.

  *Example: a hut has a ladder to its roof. A soldier with 5 health is on the roof, an alien with 1 is inside, and another alien with 4
  stands outside, right at the wall. The hut falls. The soldier loses 5 health and the first alien 1, and both are dead. The second alien
  still has 4.*
- The unit whose damage left too few supports has caused all of this. The events name it when somebody dies of the collapse.
- When several buildings fall at the end of the same turn, all of them fall before anybody looks whether the battle is over.

## What a team knows

- Everybody knows the map at the start, and learns of every obstacle that breaks, every door that moves and
  every building that falls.
- A team sees what at least one of its units sees now. It remembers where it last knew of an enemy, until it
  sees that tile without them, or until that enemy dies. When a building falls, it also forgets every enemy whom it last knew
  on one of its tiles, whether or not they are still there. No event says so, and none says which enemies those were. Otherwise, a team
  could tell from an enemy who is missing there that this one was dead already.
- When a building falls, a team learns of the death of an enemy in there only if it saw that enemy right before.

  *Example: the soldiers see an alien on the roof of a hut, and remember another one inside, whom they do not see any more. The hut falls,
  and both aliens die. The soldiers are told that the first one is dead. Of the second one, they learn nothing, and they do not know any
  more where it is.*
- An enemy who is watched while taking a step is known to be on the new tile, even if that is out of sight. The team remembers
  it.
- A soldier who dies in the blast that opens a wall still tells the squad what is behind it, and so does an alien. The teams look
  around when the wall breaks, and only then are people hurt.
- Everybody notices every shot and every explosion, but a team is told who did it only if it sees them. Of a shot, it still
  learns [where it came into view](#a-shot-from-out-of-view). Of an explosion, it learns on which tile it was, and not from where somebody threw
  the grenade. What happens to an enemy out of view goes unnoticed. The function that decides this is `_as_known_to` in
  [`battle.py`](../src/xpired/battle.py), and in Rust it is in [`senses.rs`](../engine/src/battle/senses.rs).
- The answer to an order that is not allowed tells a team nothing that it does not know. For example, an order to shoot somebody whom
  the team does not see always gets the same answer: "The target is not an enemy in view." It does not matter whether that
  enemy is alive, is dead or was never there, or whether the weapon is empty.

## The order of events

Both sim engines MUST report the same events in the same order. That is how they are compared, event by event.

*Example: the soldier with the ID 4 shoots at the alien with the ID 6, and kills it. These are the events, and
[architecture.md](architecture.md#what-happens-on-every-order) shows what each team is told of them:*

```text
order_given      The order itself always comes first
shot_fired       With the chance, the roll, and whether it hit
unit_revealed    The aliens learn from where the shot came into their view
unit_damaged     Unit 6 loses 6 health
unit_killed      Unit 6, by unit 4. This comes right after its damage
sight_changed    The aliens no longer see what only unit 6 saw
```

**An order that is not allowed has no events at all.** For everything else, this is the order. "Look" means what a team sees, which the
next list explains. What stands in brackets happens only in some cases.

| What happens | Events |
| --- | --- |
| The battle starts | `battle_started`, `turn_started`, look |
| Any order | `order_given`, and then what follows for this order |
| A step of a move | (For each closed door on the way: `door_used`, look. After the last of them: shots on overwatch), `unit_moved`, look, (shots on overwatch) |
| A door, used from beside it | `door_used`, look |
| A door that cannot move | `door_blocked`, (`unit_revealed` for its user), (`unit_revealed` for the other one). A move ends here. Whom the other team sees already is not revealed. |
| A reload | `reloaded` |
| Going on overwatch | `overwatch_set` |
| A shot, also on overwatch | `shot_fired`, (`unit_revealed`), (broken glass), (damaged cover), (hurt), (look) |
| A grenade | (Broken glass), `grenade_exploded`, (other damaged obstacles), (hurt), look |
| Obstacles are damaged | `obstacle_damaged` for each, (if one broke: look, and then `building_weakened` for each building that is about to collapse) |
| Somebody is hurt | `unit_damaged`, (`unit_killed`) |
| A building falls | `building_collapsed`, `unit_damaged` and `unit_killed` for each who was inside, look |
| The end of a turn | (Buildings that fall), and then `turn_started`, or `battle_ended` after the last turn |
| A team has nobody left | `battle_ended`, in the place of the last look |

- **What a team sees:** the change in tiles, and then the enemies that it spotted or lost, by ID, all in one row. The soldiers
  come before the aliens. These are the events `sight_changed`, with the numbers of the tiles from the lowest to the highest, and
  `unit_spotted` and `unit_lost`, one for each enemy. What did not change has no event. This follows every step, every door that moves, every time that something breaks,
  and the end of an attack that hurt somebody.
- **Damage to obstacles:** every one that was damaged. If one broke, what the teams see now, and then
  buildings that are about to collapse.
- **A shot:** the shot, where it [came into view](#a-shot-from-out-of-view), broken glass, damaged cover, damage to the target. Where it
  came into view comes only if the other team does not see the shooter.
- **Damage** is reported in full, also when it is more than somebody had left. So an alien with 4 health can lose 6, and has 0 then.
  The same goes for obstacles.
- **A grenade:** broken glass, the explosion, the other damaged obstacles, and then who is hurt. The explosion
  lists the tiles where it hurts people, by position, but only those with passable ground.
- **A blocked door:** that it is blocked, where its user is, and where the other one is, each only for a team that does not see them.
- **A building that falls:** the building, everybody inside by their IDs, and then what the teams see now.
- Glass breaks in the order in which it is reached, and then by ID. Each pane reports the health of the
  strongest one as its damage. So when a shot goes through a pane with 1 health and one with 3, both report a damage of 3.

## Maps

The map generator throws a map away and makes another one from the same dice, unless all of this is true. The dice go on with the
next numbers then, and do not start again.

- Every soldier starts at least 13 tiles from every alien, so that nobody sees an enemy before the first move.
- Every tile that people can stand on can be reached from where the soldiers start.
- The cheapest way from the middle of one squad to the middle of the other costs at most twice as much as a
  straight walk over open ground. Such a walk counts 2 for each tile of the distance, rounded down.

  *What the code does today: both sim engines take the third unit of each squad for "the middle". They count units row by row, so
  this is not always the one that stands in the middle. Which of the two is right is still open (#0097).*
- From every tile of that way, a tile with cover on some side is at most 6 movement points away. These are what steps cost, so that
  is 3 steps over open ground.

How it lays out land and buildings is no rule, and it can change at any time. Both sim engines still have to
make the same map, so they roll the dice for the same questions in the same order. The comments in
[`terrain.rs`](../engine/src/terrain.rs) and [`terrain.py`](../src/xpired/terrain.py) describe it.

## Bots

How a bot chooses is no rule, and it can change at any time. Both sim engines still have to choose the same,
ties included. The comments in [`bots.rs`](../engine/src/bots.rs) describe it best. When the two choose differently, somebody has to
[decide](adr/0003-python-engine-as-witness.md#who-decides-when-the-rules-say-nothing), and write it down there.

## Where both sim engines are wrong

- When a wall on the ground level that has no ground on either side is destroyed, its edge still blocks sight as
  if ground were there. `tests/slow_sight.py`, a third program that only follows the rules of sight, has it right. While such a wall still stands, it blocks below its
  foot too, for the same reason, although it should only block from its foot up. There `slow_sight.py` makes the same mistake, so the
  comparison does not report it. None of 1,500 generated maps
  has such a wall. Only a map that somebody makes by hand can have one, over a hole in the ground.

## Decided, but not built yet

- Whatever still stands after an explosion will protect the obstacles behind it too, and not only people
  (#0087). Until then, the rule above holds in both sim engines.
