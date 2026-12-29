# ADR0010 · Show a scale model in real light

**Accepted · 2026-12-28**

This says how the game is going to look, and why. Nothing of it is built yet.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

After Terry had played the first whole battles in Unreal, on December 28, 2026, the rules were fine, and the graphics were not: "More worried about getting us towards better than
potato graphics than game balance right now". Soldiers are pegs, aliens are cones, and nothing has a light. What should the game look like?

Everything we draw is made by code, because AI agents build this game and nobody here paints or animates. And the repository is public, so most models that one can buy MUST NOT be in it.

## Decision

**A battle looks like a finely built scale model in real light. What your squad sees has color and shadows. Everything else is a cold drawing of itself, almost black.**

Think of a model railway on a dark table. Vega stands in a doorway in full color, and the frame of the window throws its shadow across the floor. One wall farther, the same house is
only lines. Out of that black comes a red streak, and its flash lights the wall beside the door.

### Light and the dark

- **What is in view comes from the rules, tile by tile, and never from a lamp.** Every material reads it from one small picture with a dot for each tile. A light MUST NOT say
  anything else than the rules do.
- **What is out of view is dark at every hour.** It keeps a hint of its own color, as today, so that the desert does not look like Antarctica. At the start of a battle, about two thirds of the ground are
  out of view.
- **The place decides the hour:** night in a town, dusk on snow and sand, noon where the sun belongs. We build night and noon first.
- **One sun or moon has real shadows.** Around the soldiers, the light is a little warmer. When one of them dies, the warmth fades, and the dark takes that part of the map back.
- **There are no lamps on soldiers and no street lights.** Beside high cover, a soldier sees a third of the ground only by leaning around the corner. A lamp would leave exactly that in the dark.

### People, houses and things

- **A soldier is a jointed figure** of about 12 stiff parts, who kneels behind low cover and leans against high cover. The weapon has an outline that nobody mistakes, because the game has to show who has which.
- **A Lurker is a red shell without a face, on three long, thin legs.** When it fires, the shell opens, and inside it is white-hot. It MUST NOT show anything that the team was not told, such as that it aims.
- **Figures always stay readable.** Each side of a part has its own fixed brightness, as the boxes have today. A flash can add light, and no shadow takes any away. Around each figure is one white and one dark line,
  drawn last, in exact colors.
- **Houses and things** are made by recipes in code: a car is a body, a cabin, four wheels and two lights. In view, edges have a line in a darker shade of their own color, and corners are darker.
- **A shot is a glowing streak,** and its flash lights what is around it.

### What the player has to read

- **Cover shows before a move.** Every tile that a soldier can reach, and that has cover, has a small tick on each protected side. Under the mouse, large shields show how good it is.
- **One line goes around everything that can be reached,** instead of a bright frame on every tile.
- **The odds are large** and stand beside the target.
- **Signs are exact.** Texts, lines and frames get no light, and keep the contrast of [colors.md](../colors.md). The colors of grounds and things in there become colors of paint, and the finished picture is what we measure.

### How it is made

- The simpler way to draw in Unreal, called forward shading, stays. Only with it can the graphics card smooth thin lines by itself.
- Lumen, Unreal's system for light that bounces, stays off.
- Everything is ours, or under CC0, which allows everybody to pass it on. Such files go into `vendored`. Nothing from Epic's store gets into the repository.
- On Terry's workstation, a picture at 3840 x 2160 SHOULD take at most 10 milliseconds, and MUST NOT take more than 16.7. Each step is measured before the next one begins.

## Why

Three designs were written on the same evening, by Fable 5.2/xhigh, Opus 5.6/xhigh and the architect, and nobody had seen another one. All three were a night on a scale model. Then the two others looked for what was wrong with all
three. Terry had made the architect the tiebreaker.

- **It keeps what was fun.** A shot out of the dark was "AWESOME" for Terry, and the dark was scary, without any light, sound or art.
- **It plays to our strength.** Simple shapes look poor under a bright lamp. In a model with good light and real shadows, they look as if somebody had meant them.
- **It shows what cost Terry the first battle.** In two battles, 10 of the 12 shots of the aliens were at somebody without cover on that side, and the game shows cover only after the move.

**What changed in the second round:**

| All three, or one of us, wanted | Now | Because |
| --- | --- | --- |
| Night everywhere | The hour of the place | Terry was afraid of not knowing, and not of the night. More than 20 kinds of places would all have turned blue |
| Out of view without color | With a hint of it | The same, and on gray streets nobody would have seen the difference |
| A lamp for each soldier | A warmer light from the rules | The shadow of the lamp would have contradicted them |
| Street lamps (the architect) | None | Our maps have none, and light where nobody looks says the wrong thing |
| Cover only under the mouse (the architect) | A tick on every tile too | Nobody wants to search 40 tiles with the mouse |
| Figures in one flat color (Fable) | A fixed brightness for each side | Twelve parts in one color are a blob |

**What we did not choose:**

- **Realistic, like many large games.** It needs many models and animations, which we would have to buy, and could not keep in a public repository.
- **Flat ink drawings.** They are easy to read and cheap. We take them for what is out of view, and for everything if the light makes the game hard to read.

**What speaks against it:** nobody has built or measured any of it. Figures made by code may still look like toys that nobody finished.

## The order

Each step has to be a leap that one can see. It is a proposal for the planning of the next sprint (#0175).

1. **Light and the dark,** at night and at noon, on a street, on snow and on sand, with the streak and the flash of a shot. The boxes stay.
2. **Cover before a move,** the line around what can be reached, and large odds.
3. **Bodies** for soldiers and Lurkers, standing and kneeling.
4. **They move:** walk, aim, fire and fall.
5. **Houses and ground** with frames, steps and materials.
6. **Things break,** and the 20 most common things get their recipes.

*Why bodies come before movement: a walk is about joints, and a peg has none.*

## When to reopen

- After step 1, somebody has to search for a unit or a tile. First make it brighter. If it is not scary any more then, take the ink drawings.
- After step 5, a picture of a town does not look like a town. Then take a collection under CC0 for things and figures, and keep the light.
- Forward shading is slower than the other way, or looks clearly worse. Measure both in step 1. Switching takes two lines in [`DefaultEngine.ini`](../../unreal/Config/DefaultEngine.ini).
- Terry does not like it. Nothing in here is hard to change.
