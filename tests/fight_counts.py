"""Count what comes up in battles. A comparison proves nothing about what never did."""

from collections.abc import Iterable
from dataclasses import fields
from itertools import chain
from typing import override

from xpired.battle import (
    Battle,
    ShotOdds,
    Unit,
    blast_tiles,
    glass_in_the_way,
    obstacles_in_blast,
    shot_odds,
)
from xpired.choices import Blast, UnitChoices, blast_of
from xpired.events import (
    SIDES,
    UNKNOWN_UNIT,
    BattleEnded,
    BattleStarted,
    BuildingCollapsed,
    BuildingWeakened,
    DoorBlocked,
    DoorUsed,
    EnemySighted,
    Event,
    GrenadeExploded,
    Move,
    ObstacleDamaged,
    Order,
    OrderGiven,
    Overwatch,
    OverwatchSet,
    Reload,
    Reloaded,
    Shoot,
    ShotFired,
    Side,
    SightChanged,
    TeamBriefed,
    ThrowGrenade,
    TurnStarted,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UnitRevealed,
    UnitSpotted,
    UseDoor,
    other_side,
)
from xpired.map_data import (
    ANYTHING,
    DIRECTIONS,
    EXPLOSIONS,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
    distance_squared,
    edge_beside,
)
from xpired.rules import RULES, Rules

ORDERS: dict[type[Order], str] = {
    Move: "a move",
    Shoot: "a shot",
    ThrowGrenade: "a throw",
    Overwatch: "overwatch",
    Reload: "reloading",
    UseDoor: "a door",
}

# Every kind of event.
_EVENTS: dict[type[Event], str] = {
    BattleStarted: "The battle started",
    TeamBriefed: "A side learned how the battle starts",
    TurnStarted: "A turn started",
    OrderGiven: "An order was given",
    UnitMoved: "A unit moved",
    SightChanged: "A side saw other tiles",
    UnitSpotted: "An enemy was spotted",
    EnemySighted: "A side learned everything about an enemy",
    UnitLost: "An enemy was lost from view",
    UnitRevealed: "An unseen unit was revealed",
    ShotFired: "A shot was fired",
    GrenadeExploded: "A grenade exploded",
    ObstacleDamaged: "An obstacle was damaged",
    BuildingWeakened: "A building was weakened",
    BuildingCollapsed: "A building collapsed",
    DoorUsed: "A door was used",
    DoorBlocked: "A door was blocked",
    UnitDamaged: "A unit was hurt",
    UnitKilled: "A unit was killed",
    OverwatchSet: "A unit went on overwatch",
    Reloaded: "A unit reloaded",
    BattleEnded: "A battle ended",
}
# Events that leave out who did it when a side did not see that.
_NAMELESS: dict[type[Event], str] = {
    UnitRevealed: "Somebody unknown was revealed",
    ShotFired: "Somebody unknown fired",
    GrenadeExploded: "Somebody unknown threw a grenade",
    DoorUsed: "Somebody unknown used a door",
    DoorBlocked: "Somebody unknown was held up by a door",
    UnitKilled: "Somebody unknown killed a unit",
}
# Events that a side does not learn of at all when it did not see them.
_HIDDEN: dict[type[Event], str] = {
    UnitMoved: "An enemy moved unseen",
    UnitDamaged: "An enemy was hurt unseen",
    UnitKilled: "An enemy died unseen",
    OverwatchSet: "An enemy went on overwatch unseen",
    Reloaded: "An enemy reloaded unseen",
}

_CAUSES = (
    "a shot",
    "a critical shot",
    "a reaction shot",
    "an explosion",
    "a building that collapses",
)

# Part of what the sim engine says when it refuses an order, and what that means. Three more reasons
# share one message, and `count_refusal` tells them apart by looking at the unit.
_REFUSALS = {
    "has no actions left": "the unit had no actions left",
    "actions to fire": "the unit had too few actions to fire",
    "is out of ammunition": "the unit was out of ammunition",
    "is already loaded": "the unit was loaded already",
    "is not beside a door": "the unit was not beside that door",
    "something is in its way": "something was in the way of the door",
    "is not an enemy in view": "the target was no enemy in view",
    "has no shot at": "the unit had no shot",
    "has no grenades": "the unit had no grenades",
    "too far to throw to": "the tile was too far to throw to",
    "can see that tile": "nobody saw the tile",
    "Something solid": "something solid was in the way of the throw",
    "needs at least one step": "the path was empty",
    "There is no way from": "a step was impossible",
    "Somebody is standing at": "somebody stood on the path",
    "That path costs": "the path was too long",
}

_NAMES = (
    *_EVENTS.values(),
    *_NAMELESS.values(),
    *_HIDDEN.values(),
    *(f"A unit was hurt by {cause}" for cause in _CAUSES),
    *(f"A unit died from {cause}" for cause in _CAUSES),
    "A unit was killed by its own side",
    "A setup was refused",
    "A setup with an odd number was refused",
    "A setup with an odd number was accepted",
    *(f"The rules had another {field.name}" for field in fields(Rules)),
    "Obstacles were not listed in the order of their IDs",
    "Units were not listed in the order of their IDs",
    "The soldiers won",
    "The aliens won",
    "Both sides died at once",
    "A battle reached the turn limit",
    "A battle ended in the first turn",
    "A unit used more than two actions in a turn",
    *(f"Refused because {reason}" for reason in _REFUSALS.values()),
    "Refused because there was no such unit",
    "Refused because the unit was dead",
    "Refused because it was the other side's turn",
    "Refused because the battle was over",
    *(f"Refused {order} without actions left" for order in ORDERS.values()),
    *(f"Refused {order} with too few actions" for order in ("a shot", "overwatch")),
    *(f"Refused {order} without ammunition" for order in ("a shot", "overwatch")),
    "Refused to shoot at an enemy out of view",
    "Refused to shoot at a dead unit",
    "Refused to shoot at a friend",
    "Refused to shoot at a unit that does not exist",
    "Refused to use an obstacle that is no door",
    "Refused to move a door toward somebody known",
    "Refused to move a door toward an obstacle or a missing floor",
    "A step went straight",
    "A step went diagonally",
    "A step went over an obstacle",
    "A step went over rubble",
    "A step went up a ledge",
    "A step went down a ledge",
    "A step went through an open door",
    "A step went onto a slope",
    "A step went onto hard ground",
    "Somebody climbed up a link",
    "Somebody climbed down a link",
    "A move took several steps",
    "A move was not the shortest way",
    "A move stopped at somebody unseen",
    "A move stopped at a blocked door",
    "A move went on after a reaction shot",
    "Somebody died on the way",
    "Somebody died while opening a door",
    "A side saw where a step out of view led",
    "A door was opened on the way",
    "A door was opened from beside it",
    "A door was closed from beside it",
    "A door on an upper floor was used",
    "A door that meets another at a corner was used",
    "One of two doors on an edge was used",
    "A door was held by somebody unseen",
    "Two people found each other at a door",
    *(
        f"A {kind} {result}"
        for kind in ("shot", "reaction shot")
        for result in ("hit", "hit the cover", "missed")
    ),
    "A shot was critical",
    "The target was in the open",
    "The target was in cover behind something on a tile",
    "The target was in cover behind something on an edge",
    "The target was in cover behind the ground",
    "The target was in cover behind rubble",
    "The target was in cover behind a door",
    "The target was in poor cover and flanked",
    "Something in a ditch gave less cover",
    "The target was flanked",
    "The target was not flanked",
    "The shooter had the height bonus",
    "The shooter was too low for the height bonus",
    "The shooter was close",
    "The shooter was far away",
    "The chance was as low as it can be",
    "The chance was as high as it can be",
    "The shooter leaned out",
    "The target leaned out",
    "The first line was not the best one",
    "Only a teammate saw the target",
    "Somebody unseen by the target's side fired",
    "An unseen shooter leaned into view",
    "An unseen shooter stood on the last tile out of view",
    "A shot came into view away from the shooter",
    "A shot came into view over an upper floor",
    "A shot came into view where nobody can stand",
    "A shot went out of view and came back into it",
    "A weapon tore down cover with a hit or a miss",
    "A weapon that tears hit the ground",
    "Cover was too tough for a shot",
    "Cover broke",
    "A shot broke glass",
    "A grenade on a line broke glass",
    "A grenade in an arc broke glass",
    "Several glass walls broke at once",
    "Glass broke on an upper floor",
    "Glass broke where a line goes through a corner",
    "Glass broke that nothing else breaks",
    "A grenade took another way around glass",
    "An explosion reached something only because glass broke on the way",
    "A grenade flew on a line",
    "A grenade flew in an arc over something",
    "A second grenade was thrown",
    "An explosion hurt nobody",
    "An explosion hurt an enemy",
    "An explosion hurt a friend",
    "An explosion hurt whoever threw it",
    "An explosion hurt several people",
    "An explosion hurt somebody on another level",
    "An explosion was at another height than somebody near",
    "Something that still stood protected somebody",
    "An explosion broke what protected somebody",
    "An explosion damaged something without breaking it",
    "Something was too tough for an explosion",
    "A building was weakened by the soldiers",
    "A building was weakened by the aliens",
    "A building was weakened by a shot",
    "Several buildings were weakened at once",
    "A weakened building was damaged again",
    "Several buildings fell in one turn",
    "A building left rubble",
    "A building left nothing",
    "Somebody died on the ground floor of a building",
    "Somebody died between two floors of a building",
    "Somebody died on the roof of a building",
    "Somebody survived right beside a building that fell",
    "A side saw an enemy die in a building",
    "A side did not see an enemy die in a building",
    "A side forgot an enemy who died in a building",
    "A side forgot an enemy who had left a building that fell",
    "An enemy died in a building and was last known elsewhere",
    "A building fell on the last of both sides",
    "A side knew of an enemy it did not see",
    "A side forgot a tile because nobody was there",
    "A side spotted an enemy on overwatch",
    "A side spotted an enemy that was hurt",
    "Somebody was offered a shot",
    "Somebody was offered several shots",
    "Somebody was offered a throw",
    "Somebody was offered overwatch",
    "Somebody was offered to reload",
    "Somebody was offered a door",
    "Somebody beside a door was not offered it",
    "Somebody had no actions left to choose from",
    "A door that will be open was not offered as cover",
    "There was nothing to choose after the battle",
    "A side asked about an explosion that hurts nobody",
    "A side asked about an explosion that hurts a friend",
    "A side asked about an explosion that hurts an enemy",
    "A side asked about an explosion near somebody it does not see",
    "A side asked about a grenade that would break a building",
    "A throw broke the buildings that its preview named",
    "A throw broke several buildings that its preview named",
    "A throw broke a building with the glass on its way",
    "Refused to say what a throw would do",
)

# How often each of these came up. `compare_fights.py` fails when one stays at 0. That once showed
# that no door had ever been closed.
COVERED = dict.fromkeys(_NAMES, 0)


def count(name: str, times: int = 1) -> None:
    """Count something that is in the list. Anything else is a spelling mistake, and a `KeyError`.

    `times` is often a comparison. `True` counts as 1, and `False` as 0.
    """
    COVERED[name] += times


class CountingBattle(Battle):
    """A battle that goes exactly like any other, and counts what happens in it.

    Two sim engines that agree prove nothing about a rule that never came up, so we have to know
    what did. The sim engine itself should not have to count anything only for a test. So this class
    takes its place: whoever calls `_throw` gets the one here. It looks at the battle, lets
    `super()` do the real work, and looks again. Some things can only be seen before, such as a wall
    that is about to break.

    Nothing here may change the battle or roll the dice. The names with an underscore belong to
    `Battle`. When one changes there, `@override` makes the type checker complain here.
    """

    @override
    def __init__(self, setup: BattleStarted) -> None:
        self._order: Order | None = None
        self._cause = ""
        self._used: dict[int, int] = {}
        # This already records events, and so it calls `_record` below, which needs the three lines
        # above.
        super().__init__(setup)
        for field in fields(Rules):
            other = getattr(setup.rules, field.name) != getattr(RULES, field.name)
            count(f"The rules had another {field.name}", other)
        ids = [obstacle.id for obstacle in setup.map.obstacles]
        count("Obstacles were not listed in the order of their IDs", ids != sorted(ids))
        ids = [unit.id for unit in setup.units]
        count("Units were not listed in the order of their IDs", ids != sorted(ids))

    @override
    def _record(self, event: Event) -> None:
        count(_EVENTS[type(event)])
        match event:
            case OrderGiven():
                self._count_order(event.order)
            case ShotFired():
                self._cause = {"critical": "a critical shot"}.get(event.result, "a shot")
                self._cause = "a reaction shot" if event.reaction else self._cause
            case GrenadeExploded():
                self._cause = "an explosion"
            case BuildingCollapsed():
                self._cause = "a building that collapses"
            case BuildingWeakened():
                count(f"A building was weakened by the {other_side(event.side)}")
                count("A building was weakened by a shot", isinstance(self._order, Shoot | Move))
            case UnitDamaged() | UnitKilled():
                self._count_harm(event)
            case BattleEnded():
                self._count_end(event)
            case TurnStarted():
                self._used.clear()
            case _:
                pass
        super()._record(event)

    @override
    def _as_known_to(self, side: Side, event: Event) -> Event | None:
        known = super()._as_known_to(side, event)
        if known is None:
            if type(event) in _HIDDEN:
                count(_HIDDEN[type(event)])
        elif isinstance(known, TeamBriefed):
            count(_EVENTS[TeamBriefed])
        elif isinstance(known, EnemySighted):
            count(_EVENTS[EnemySighted])
            count("A side spotted an enemy on overwatch", known.overwatch)
            count("A side spotted an enemy that was hurt", known.hp < known.unit.hp)
        elif UNKNOWN_UNIT in (getattr(known, "unit", None), getattr(known, "by", None)):
            count(_NAMELESS[type(known)])
        return known

    def _count_harm(self, event: UnitDamaged | UnitKilled) -> None:
        if isinstance(event, UnitDamaged):
            count(f"A unit was hurt by {self._cause}")
            return
        count(f"A unit died from {self._cause}")
        same = self.units[event.unit].side == self.units[event.by].side
        count("A unit was killed by its own side", same)

    def _count_order(self, order: Order) -> None:
        self._order = order
        if isinstance(order, Move | Reload | UseDoor):
            self._used[order.unit] = self._used.get(order.unit, 0) + 1
            count("A unit used more than two actions in a turn", self._used[order.unit] > 2)

    def _count_end(self, event: BattleEnded) -> None:
        if event.winner:
            count(f"The {event.winner} won")
        elif event.reason == "turn_limit":
            count("A battle reached the turn limit")
        else:
            count("Both sides died at once")
        count("A battle ended in the first turn", event.turn == 1)

    @override
    def _move(self, unit: Unit, path: tuple[Position, ...]) -> None:
        start, taken, hp = unit.position, len(self.events), unit.hp
        cheapest = self.map.paths.reach(start, unit.setup.speed, self.occupied(unit.side))
        steps = zip((start, *path), path, strict=False)
        cost = sum(self.map.paths.step_cost(*step) or 0 for step in steps)
        count("A move was not the shortest way", cost > cheapest[path[-1]][0])
        super()._move(unit, path)
        events = self.events[taken:]
        moves = [event for event in events if isinstance(event, UnitMoved)]
        self._count_steps(start, moves)
        count("A move took several steps", len(moves) > 1)
        shot = any(isinstance(event, ShotFired) for event in events)
        count("A move went on after a reaction shot", shot and unit.position == path[-1])
        blocked = any(isinstance(event, DoorBlocked) for event in events)
        count("A move stopped at a blocked door", blocked)
        if unit.alive and unit.position != path[-1] and not blocked:
            count("A move stopped at somebody unseen")
        if hp and not unit.alive:
            count("Somebody died on the way")
            opened = [index for index, event in enumerate(events) if isinstance(event, DoorUsed)]
            stepped = [index for index, event in enumerate(events) if isinstance(event, UnitMoved)]
            last = max(opened, default=-1) > max(stepped, default=-1)
            count("Somebody died while opening a door", last)

    @override
    def _refresh_sight(self) -> None:
        # Every step ends here, while the map is still as it was during the step. `self.sight` is
        # even older: `super()` is about to work out what the teams see now.
        event = self.events[-1]
        if isinstance(event, UnitMoved) and isinstance(self._order, Move):
            unit = self.units[event.unit]
            seen = unit.id in self.spotted[other_side(unit.side)]
            out = event.to not in self.sight[other_side(unit.side)]
            count("A side saw where a step out of view led", seen and out)
        super()._refresh_sight()

    def _count_steps(self, start: Position, moves: Iterable[UnitMoved]) -> None:
        """Count the steps of a move that is over, when all of its doors are open."""
        grid, here = self.map, start
        for event in moves:
            to, before = event.to, here
            here = to
            count("A step went onto a slope", grid.tiles[to].rise > 0)
            count("A step went onto hard ground", grid.terrain_at(to).cost > 0)
            dx, dy = to.x - before.x, to.y - before.y
            if to.level != before.level:
                count(f"Somebody climbed {'up' if to.level > before.level else 'down'} a link")
            elif abs(dx) + abs(dy) == 1:
                count("A step went straight")
                edge = edge_beside(before, dx, dy)
                barrier = grid.barriers.get(edge)
                kinds = {grid.obstacles[each].kind for each in (barrier.owners if barrier else ())}
                count("A step went over an obstacle", bool(kinds - {"rubble"}))
                count("A step went over rubble", "rubble" in kinds)
                # `steps` says how much higher the tile to the east or south of an edge is. On the
                # way north or west, `dx + dy` is -1, which turns that around.
                step = grid.steps.get(edge, 0) * (dx + dy)
                count("A step went up a ledge", step > 0)
                count("A step went down a ledge", step < 0)
                through = any(grid.obstacles[door].edge == edge for door in grid.open_doors)
                count("A step went through an open door", through)
            else:
                count("A step went diagonally")

    @override
    def _use_door(self, unit: Unit, door: int) -> bool:
        obstacle = self.map.obstacles[door]
        space = obstacle.swings_into
        holder = self.unit_at(space) if space else None
        known = holder is not None and holder.position in self.occupied(unit.side)
        doors = [each for each in self.map.obstacles.values() if each.starts_open is not None]
        moved = super()._use_door(unit, door)
        if not moved:
            count("A door was held by somebody unseen", holder is not None and not known)
            mutual = sum(isinstance(event, UnitRevealed) for event in self.events[-2:]) == 2
            count("Two people found each other at a door", mutual)
            return moved
        if isinstance(self._order, Move):
            count("A door was opened on the way")
        else:
            is_open = door in self.map.open_doors
            count(f"A door was {'opened' if is_open else 'closed'} from beside it")
        edge = obstacle.edge
        if edge:
            count("A door on an upper floor was used", edge.level > 0)
            others = [each.edge for each in doors if each.id != door and each.edge]
            count("One of two doors on an edge was used", edge in others)
            corner = any(other != edge and _meet(edge, other) for other in others)
            count("A door that meets another at a corner was used", corner)
        return moved

    @override
    def _fire(self, unit: Unit, target: Unit, *, reaction: bool = False) -> None:
        grid, rules, start = self.map, self.setup.rules, len(self.events)
        odds = shot_odds(grid, unit.setup, unit.position, target.position, reaction=reaction)
        owner = grid.obstacles[odds.cover_owner] if odds.cover_owner is not None else None
        self._count_cover(owner, odds.cover, target.position)
        count("The target was flanked" if odds.flanked else "The target was not flanked")
        height = grid.tiles[unit.position].middle - grid.tiles[target.position].middle
        count("The shooter had the height bonus", height >= rules.bonus_height)
        too_low = 0 < height < rules.bonus_height
        count("The shooter was too low for the height bonus", too_low)
        far = distance_squared(unit.position, target.position)
        count("The shooter was close", far < rules.close_range**2)
        count("The shooter was far away", far >= (rules.close_range + 1) ** 2)
        count("The chance was as low as it can be", odds.chance == rules.lowest_chance)
        count("The chance was as high as it can be", odds.chance == rules.highest_chance)
        count("The shooter leaned out", odds.start != unit.position)
        count("The target leaned out", odds.end != target.position)
        lines = grid.sight.sight_lines(unit.position, target.position)
        # `sight_lines` has the line without leaning first, if that one is open.
        count("The first line was not the best one", (odds.start, odds.end) != lines[0])
        view = grid.sight.visible_from(unit.position, unit.setup.sight)
        count("Only a teammate saw the target", target.position not in view)
        unseen = unit.id not in self.spotted[target.side]
        count("Somebody unseen by the target's side fired", unseen)
        if unseen:
            self._count_unseen_shot(unit, target.side, odds)
        glass = grid.sight.shattered_by(odds.start, odds.end)
        self._count_glass("A shot", glass, odds.start, odds.end)
        super()._fire(unit, target, reaction=reaction)
        shot = self.events[start]
        if not isinstance(shot, ShotFired):
            raise TypeError("A shot has to be the first thing that happens.")
        self._count_result(shot, unit, owner, odds.cover)

    def _count_unseen_shot(self, unit: Unit, side: Side, odds: ShotOdds) -> None:
        told = self._last_out_of_view(side, unit, odds.start, odds.end)
        leaned = odds.start in self.sight[side]
        count("An unseen shooter leaned into view", leaned)
        exact = told == unit.position and not leaned
        count("An unseen shooter stood on the last tile out of view", exact)
        away = told not in (unit.position, odds.start)
        count("A shot came into view away from the shooter", away)
        count("A shot came into view over an upper floor", told.level > 0)
        count("A shot came into view where nobody can stand", not self.map.standable(told))
        way = self.map.sight.tiles_below(odds.end, odds.start)
        hidden = told in way and any(tile in self.sight[side] for tile in way[way.index(told) :])
        count("A shot went out of view and came back into it", hidden)

    def _count_cover(self, owner: ObstacleData | None, cover: int, target: Position) -> None:
        if not cover:
            count("The target was in the open")
        elif owner is None:
            count("The target was in cover behind the ground")
        else:
            where = "a tile" if owner.tiles else "an edge"
            count(f"The target was in cover behind something on {where}")
            count("The target was in cover behind rubble", owner.kind == "rubble")
            count("The target was in cover behind a door", owner.starts_open is not None)
            low = 0 < cover < self.setup.rules.low_cover
            count("The target was in poor cover and flanked", low)
        grid = self.map
        for dx, dy in DIRECTIONS:
            edge = edge_beside(target, dx, dy)
            barrier = grid.barriers.get(edge)
            step = grid.steps.get(edge, 0) * (dx + dy)
            tall = barrier and any(grid.obstacles[each].tiles for each in barrier.owners)
            count("Something in a ditch gave less cover", bool(step < 0 and tall))

    def _count_result(
        self, shot: ShotFired, unit: Unit, owner: ObstacleData | None, cover: int
    ) -> None:
        kind = "A reaction shot" if shot.reaction else "A shot"
        results = {
            "hit": f"{kind} hit",
            "cover": f"{kind} hit the cover",
            "miss": f"{kind} missed",
            "critical": "A shot was critical",
        }
        count(results[shot.result])
        tears = unit.setup.weapon.tears
        damages = tears or shot.result == "cover"
        count("A weapon that tears hit the ground", tears and cover > 0 and owner is None)
        if owner and damages:
            tough = owner.toughness > ANYTHING
            count("Cover was too tough for a shot", tough)
            torn = tears and shot.result != "cover" and not tough
            count("A weapon tore down cover with a hit or a miss", torn)
            count("Cover broke", owner.id not in self.map.obstacles and not tough)

    def _count_glass(
        self, what: str, panes: tuple[int, ...], start: Position, end: Position
    ) -> None:
        if not panes:
            return
        broken = [self.map.obstacles[pane] for pane in panes]
        count(f"{what} broke glass")
        count("Several glass walls broke at once", len(broken) > 1)
        upstairs = any(pane.edge and pane.edge.level for pane in broken)
        count("Glass broke on an upper floor", upstairs)
        diagonal = abs(end.x - start.x) == abs(end.y - start.y) > 0
        count("Glass broke where a line goes through a corner", diagonal)
        tough = any(pane.toughness > EXPLOSIONS for pane in broken)
        count("Glass broke that nothing else breaks", tough)

    @override
    def _throw(self, unit: Unit, at: Position) -> None:
        grid, sight, start = self.map, self.map.sight, unit.position
        grenade = unit.grenades[0]
        count("A second grenade was thrown", len(unit.grenades) < len(unit.setup.grenades))
        lines = sight.sight_lines(start, at)
        count("A grenade flew on a line" if lines else "A grenade flew in an arc over something")
        panes = [sight.shattered_by(*line) for line in lines]
        used = glass_in_the_way(grid, start, at)
        # There is glass on the first line, but the way that the grenade takes has none.
        around = bool(panes and panes[0] and not used)
        count("A grenade took another way around glass", around)
        if used:
            way = "on a line" if used in panes else "in an arc"
            line = lines[panes.index(used)] if used in panes else (start, at)
            self._count_glass(f"A grenade {way}", used, *line)
        near = {
            each.id: each.position
            for each in self.units.values()
            if each.alive and distance_squared(each.position, at) <= grenade.blast
        }
        open_before = blast_tiles(grid, at, grenade.blast)
        height = grid.tiles[at].middle
        beside = [at, *(at._replace(x=at.x + dx, y=at.y + dy) for dx, dy in DIRECTIONS)]
        tough = [each for each in grid.obstacles.values() if each.toughness > EXPLOSIONS]
        held = any(not set(beside).isdisjoint(each.tiles) for each in tough)
        parts = {each for building in grid.structures.values() for each in building.supports}
        first = len(self.events)
        preview = blast_of(self, ThrowGrenade(unit.id, at))
        known = {each.id for each in self.living(unit.side)} | self.spotted[unit.side]
        if used:
            reached = set(obstacles_in_blast(grid, at, grenade))
            after = set(obstacles_in_blast(grid.without(used), at, grenade))
            more = not after <= reached
            count("An explosion reached something only because glass broke on the way", more)
        super()._throw(unit, at)
        self._check_preview(preview, known, self.events[first:])
        glass = bool(preview.buildings) and not parts.isdisjoint(used)
        count("A throw broke a building with the glass on its way", glass)
        count("Something was too tough for an explosion", held)
        self._count_explosion(self.events[first:], unit, near, open_before, height)

    @staticmethod
    def _check_preview(preview: Blast, known: set[int], events: list[Event]) -> None:
        """Stop when a throw does something else than its preview said right before it.

        Both sim engines can have the same mistake in their previews, and then they agree. Only this
        would notice. A preview names only people whom the side knew of, and `known` has those.
        """
        (explosion,) = (event for event in events if isinstance(event, GrenadeExploded))
        hurt = {event.unit for event in events if isinstance(event, UnitDamaged)}
        broke = tuple(each.building for each in events if isinstance(each, BuildingWeakened))
        found = Blast(tiles=explosion.tiles, units=tuple(sorted(hurt & known)), buildings=broke)
        if preview != found:
            raise AssertionError(f"The preview was {preview}, and the throw did {found}.")
        count("A throw broke the buildings that its preview named", len(broke) > 0)
        count("A throw broke several buildings that its preview named", len(broke) > 1)

    def _count_explosion(
        self,
        events: list[Event],
        unit: Unit,
        near: dict[int, Position],
        open_before: set[Position],
        height: int,
    ) -> None:
        (blast,) = (event for event in events if isinstance(event, GrenadeExploded))
        hurt = {event.unit for event in events if isinstance(event, UnitDamaged)}
        count("An explosion hurt nobody", not hurt)
        count("An explosion hurt several people", len(hurt) > 1)
        for each in hurt:
            same = self.units[each].side == unit.side
            count(f"An explosion hurt {'a friend' if same else 'an enemy'}")
            count("An explosion hurt whoever threw it", each == unit.id)
            other = near[each].level != blast.at.level
            count("An explosion hurt somebody on another level", other)
            broke = near[each] not in open_before
            count("An explosion broke what protected somebody", broke)
        for each, tile in near.items():
            if each not in hurt:
                apart = abs(self.map.tiles[tile].middle - height)
                close = apart < self.setup.rules.blast_height
                count("Something that still stood protected somebody", close)
                count("An explosion was at another height than somebody near", not close)
        damaged = [event for event in events if isinstance(event, ObstacleDamaged)]
        left = any(event.hp for event in damaged)
        count("An explosion damaged something without breaking it", left)
        weakened = [event for event in events if isinstance(event, BuildingWeakened)]
        count("Several buildings were weakened at once", len(weakened) > 1)
        falling = [self.map.structures[number] for number in self.collapsing]
        parts = set(chain.from_iterable(building.supports for building in falling))
        again = any(event.obstacle in parts for event in damaged) and not weakened
        count("A weakened building was damaged again", again)

    @override
    def _collapse_buildings(self) -> None:
        first = len(self.events)
        super()._collapse_buildings()
        events = self.events[first:]
        fell = sum(isinstance(event, BuildingCollapsed) for event in events)
        count("Several buildings fell in one turn", fell > 1)
        nobody = not any(unit.alive for unit in self.units.values())
        count("A building fell on the last of both sides", fell > 0 and nobody)

    @override
    def _collapse(self, number: int, by: Unit) -> None:
        tiles = set(self.map.structures[number].tiles)
        inside = [unit for unit in self.units.values() if unit.alive and unit.position in tiles]
        for unit in inside:
            x, y, level = unit.position
            above = any(tile[:2] == (x, y) and tile.level > level for tile in tiles)
            count("Somebody died on the ground floor of a building", not level)
            count("Somebody died between two floors of a building", level > 0 and above)
            count("Somebody died on the roof of a building", level > 0 and not above)
            side = other_side(unit.side)
            seen = unit.id in self.spotted[side]
            count("A side saw an enemy die in a building", seen)
            count("A side did not see an enemy die in a building", not seen)
            last = self.last_known[side].get(unit.id)
            elsewhere = last is not None and last not in tiles
            count("An enemy died in a building and was last known elsewhere", elsewhere)
        dead = {unit.id for unit in inside}
        for side in SIDES:
            for enemy, tile in self.last_known[side].items():
                if tile in tiles and enemy not in self.spotted[side]:
                    died = enemy in dead
                    count("A side forgot an enemy who died in a building", died)
                    count("A side forgot an enemy who had left a building that fell", not died)
        first = len(self.events)
        super()._collapse(number, by)
        event = self.events[first]
        rubble = isinstance(event, BuildingCollapsed) and event.rubble
        count("A building left rubble" if rubble else "A building left nothing")
        near = {Position(x + dx, y + dy, level) for x, y, level in tiles for dx, dy in DIRECTIONS}
        beside = any(unit.alive and unit.position in near for unit in self.units.values())
        count("Somebody survived right beside a building that fell", beside)

    @override
    def _update_spotted(self, side: Side) -> None:
        before = dict(self.last_known[side])
        super()._update_spotted(side)
        known = self.last_known[side]
        for enemy in self.living(other_side(side)):
            forgot = enemy.id in before and enemy.id not in known
            count("A side forgot a tile because nobody was there", forgot)
            unseen = enemy.id in known and enemy.id not in self.spotted[side]
            count("A side knew of an enemy it did not see", unseen)


def _meet(edge: Edge, other: Edge) -> bool:
    """Say whether two edges have a corner in common."""

    def corners(edge: Edge) -> set[tuple[int, int, int]]:
        x, y, level, axis = edge
        end = (x, y + 1, level) if axis == WEST_EDGE else (x + 1, y, level)
        return {(x, y, level), end}

    return not corners(edge).isdisjoint(corners(other))


def count_refusal(battle: Battle, order: Order, message: str) -> None:
    if battle.ended:
        count("Refused because the battle was over")
        return
    unit = battle.units.get(getattr(order, "unit", UNKNOWN_UNIT))
    if unit is None:
        count("Refused because there was no such unit")
    elif not unit.alive:
        count("Refused because the unit was dead")
    elif unit.side != battle.active:
        count("Refused because it was the other side's turn")
    else:
        # A message without any of these parts stops the comparison, so that a new reason gets a
        # name.
        part, reason = next(each for each in _REFUSALS.items() if each[0] in message)
        count(f"Refused because {reason}")
        details = {
            "has no actions left": "without actions left",
            "actions to fire": "with too few actions",
            "is out of ammunition": "without ammunition",
        }
        if part in details:
            count(f"Refused {ORDERS[type(order)]} {details[part]}")
        if isinstance(order, Shoot) and part == "is not an enemy in view":
            target = battle.units.get(order.target)
            count("Refused to shoot at a unit that does not exist", target is None)
            count("Refused to shoot at a dead unit", target is not None and not target.alive)
            alive = target is not None and target.alive
            friend = target is not None and target.side == unit.side
            count("Refused to shoot at a friend", alive and friend)
            count("Refused to shoot at an enemy out of view", alive and not friend)
        if isinstance(order, UseDoor) and part == "is not beside a door":
            obstacle = battle.map.obstacles.get(order.door)
            solid = obstacle is not None and obstacle.starts_open is None
            count("Refused to use an obstacle that is no door", solid)
        if isinstance(order, UseDoor) and part == "something is in its way":
            space = battle.map.obstacles[order.door].swings_into
            is_free = space is not None and battle.map.standable(space)
            count("Refused to move a door toward somebody known", is_free)
            what = "an obstacle or a missing floor"
            count(f"Refused to move a door toward {what}", not is_free)


def count_choices(battle: Battle, choices: list[UnitChoices]) -> None:
    count("There was nothing to choose after the battle", battle.ended is not None)
    for each in choices:
        at = battle.units[each.unit].position
        count("Somebody was offered a shot", len(each.shots) > 0)
        count("Somebody was offered several shots", len(each.shots) > 1)
        count("Somebody was offered a throw", len(each.throws) > 0)
        count("Somebody was offered overwatch", each.overwatch)
        count("Somebody was offered to reload", each.reload)
        count("Somebody was offered a door", len(each.doors) > 0)
        held = each.actions > 0 and len(each.doors) < len(battle.map.doors_beside(at))
        count("Somebody beside a door was not offered it", held)
        count("Somebody had no actions left to choose from", not each.actions)
        for step in each.steps:
            doors = battle.map.closed_doors_between(step.before, step.to)
            if doors:
                lost = step.cover != battle.map.cover_around(step.to)
                count("A door that will be open was not offered as cover", lost)


def count_blast(battle: Battle, throw: ThrowGrenade, blast: Blast) -> None:
    side = battle.units[throw.unit].side
    sides = {battle.units[each].side for each in blast.units}
    count("A side asked about an explosion that hurts nobody", not sides)
    count("A side asked about an explosion that hurts a friend", side in sides)
    count("A side asked about an explosion that hurts an enemy", other_side(side) in sides)
    unseen = any(
        unit.alive and unit.position in blast.tiles and unit.id not in blast.units
        for unit in battle.units.values()
    )
    count("A side asked about an explosion near somebody it does not see", unseen)
    count("A side asked about a grenade that would break a building", len(blast.buildings) > 0)
