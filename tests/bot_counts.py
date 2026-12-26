"""Count what the bots decide, and why. A comparison fails when one of these never came up."""

from collections import Counter
from dataclasses import replace
from typing import override

from battle_answers import TEMPERS
from fight_counts import COVERED, count
from xpired.battle import Unit, can_throw, has_shot, hurt_by, shot_odds
from xpired.bots import (
    PATIENCE,
    POOR_SHOT,
    SNIPER_GAP,
    WORTH_A_GRENADE,
    Bot,
    Temper,
    View,
)
from xpired.events import SIDES, BattleStarted, Move, Order, Shoot, Side, ThrowGrenade
from xpired.map_data import Position, distance_squared

_COVERING = "Covering the others"
_WAITING = "Waiting for whoever holds the door"
# What a bot says about its orders, up to the first comma.
_REASONS = (
    "Getting out before the building collapses",
    "Out of ammunition",
    "A grenade beats any shot from here",
    "Better position",
    "Best shot available",
    "No good shot",
    _COVERING,
    "Covering the others from behind",
    "Closing in for a better shot",
    "Heading for an enemy's last known position",
    "Searching for the enemy",
    "Holding this position",
    "Trying the door",
    _WAITING,
    "Everyone has acted",
)

_NAMES = (
    *(
        f"A {temper} bot said: {why}"
        for temper in TEMPERS
        for why in _REASONS
        # Hunters never stop to cover the others. A careful unit does that once it has moved or
        # tried a door, so it never waits at the door.
        if (temper, why) not in {("hunter", _COVERING), ("careful", _WAITING)}
    ),
    *(f"A bot gave an order to the {side}" for side in SIDES),
    "A bot let somebody whose weapon tears down cover go first",
    "A bot had nothing useful left to do for somebody with actions",
    "A bot could not wait on overwatch, because the weapon needs more actions",
    "A bot did not reload a weapon that never holds anything",
    "A bot saw no way out of a building in time",
    "A bot needed more than one action to get out of a building",
    "A bot could not take the first step out of a building with one action",
    "A bot chose between ways out that cost the same",
    "A bot took another way out, because somebody held a door",
    "A bot kept out of a building that was about to collapse",
    "A bot chose between targets with the same chance by their hp",
    "A bot chose between targets with the same chance and hp by their IDs",
    "A bot did not take a bad shot",
    "A bot let a sniper stay for a good shot",
    "A bot let a sniper stay, because nobody could fire at it",
    "A bot let a sniper look for a better tile",
    "A bot had an enemy too far away for a grenade",
    "A bot could not throw a grenade at an enemy in reach",
    "A bot spared a friend",
    "A bot spared whoever would have thrown the grenade",
    "A bot kept a grenade that was not worth it",
    "A bot threw a grenade at several enemies",
    "A bot threw a grenade to kill somebody",
    "A bot threw a grenade, because no shot was any good",
    "A bot threw a grenade at the first of equal targets",
    "A bot threw a grenade at a later and better target",
    "A bot stayed on the best tile",
    "A bot did not move for a small gain",
    "A bot moved for the smallest gain that is enough",
    "A bot took the first of equal tiles",
    "A bot did not move to a better tile behind a held door",
    "A bot counted only half of a sniper's shot from another tile",
    "A bot found a shot at it that was worse than its own",
    "A bot lost its patience",
    "A bot was still patient",
    "A bot let a sniper follow the others",
    "A bot let a sniper wait for the others at the end of the gap",
    "A bot moved on to high cover",
    "A bot moved on to low cover",
    "A bot moved on without cover",
    "A bot did not count on a door or a low wall as high cover",
    "A bot chose between tiles that were equally good to move on to",
    "A bot found no way to its goal",
    "A bot stopped in front of a held door",
    "A bot chose between enemies at the same distance",
    "A bot chose between last known positions at the same distance",
    "A bot went beside a place where nobody can stand",
    "A bot gave up on a place where nobody can stand",
    "A bot searched straight across the map",
    "A bot searched the middle of the map",
    "A bot searched a corner of the map",
    "A bot searched beside a place where nobody can stand",
    "A bot had no place to search, because nobody can stand on the ground",
    "A bot searched where nobody had looked",
    "A bot searched where nobody had looked for the longest time",
    "A bot searched upstairs",
    "A bot chose between places to search that are equally far away",
    "A bot saw every place it could search",
)

# `compare_fights.py` fails when one of these stays at 0 too.
COVERED.update(dict.fromkeys(_NAMES, 0))


class CountingBot(Bot):
    """A bot that gives the same orders as any other, and counts how it chooses them.

    It is made like `CountingBattle` in fight_counts.py: it lets `super()` choose, and looks at
    that. A bot tells only what it chose, and not what else was possible. So much of its thinking is
    done again here, to see whether two choices were equally good, or what it decided against.
    """

    @override
    def __init__(self, setup: BattleStarted, side: Side, temper: Temper) -> None:
        super().__init__(setup, side, temper)
        # What the tiles were worth and where the goal was, for the unit that is thought about now.
        self._values: dict[Position, tuple[int, int]] = {}
        self._goal_at: Position | None = None

    @override
    def next_order(self, view: View) -> tuple[Order, str]:
        order, why = super().next_order(view)
        temper = next(name for name, each in TEMPERS.items() if each == self.temper)
        count(f"A {temper} bot said: {why.split(',')[0]}")
        count(f"A bot gave an order to the {self.side}")
        chosen = getattr(order, "unit", None)
        first = next((unit for unit in view.units if unit.actions), None)
        ahead = first is not None and chosen not in (None, first.id)
        tears = any(unit.id == chosen and unit.setup.weapon.tears for unit in view.units)
        skipped = first is not None and not first.setup.weapon.tears
        passed = ahead and tears and skipped
        count("A bot let somebody whose weapon tears down cover go first", passed)
        return order, why

    @override
    def _order_for(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        self._values = {}
        choice = super()._order_for(unit, view)
        useless = not unit.ammo and not unit.setup.weapon.clip
        count("A bot did not reload a weapon that never holds anything", useless)
        if choice is None:
            count("A bot had nothing useful left to do for somebody with actions")
            return None
        order, why = choice
        # A weapon that needs all actions of a turn, such as a sniper rifle. Nobody can move
        # and fire it in the same turn.
        slow = unit.setup.weapon.actions == view.map.rules.actions_per_turn
        if slow and self._values:
            count("A bot let a sniper look for a better tile")
        elif slow and isinstance(order, Shoot):
            count("A bot let a sniper stay for a good shot")
        if why.startswith("No good shot"):
            count("A bot was still patient", unit.actions == view.map.rules.actions_per_turn)
            count("A bot did not take a bad shot", bool(self._chances(unit, view)))
            alone = slow and unit.actions == view.map.rules.actions_per_turn and not self._values
            count("A bot let a sniper stay, because nobody could fire at it", alone)
        if isinstance(order, Shoot):
            self._count_targets(order, unit, view)
        return choice

    @staticmethod
    def _chances(unit: Unit, view: View) -> list[tuple[int, Unit]]:
        at = unit.position
        return [
            (shot_odds(view.map, unit.setup, at, enemy.position).chance, enemy)
            for enemy in view.enemies
            if unit.can_fire and has_shot(view.map, unit.setup, at, enemy.position)
        ]

    def _count_targets(self, order: Shoot, unit: Unit, view: View) -> None:
        chances = self._chances(unit, view)
        best = next(chance for chance, enemy in chances if enemy.id == order.target)
        equal = [enemy for chance, enemy in chances if chance == best]
        least = min(enemy.hp for enemy in equal)
        by_hp = any(enemy.hp > least for enemy in equal)
        count("A bot chose between targets with the same chance by their hp", by_hp)
        by_id = sum(enemy.hp == least for enemy in equal) > 1
        count("A bot chose between targets with the same chance and hp by their IDs", by_id)

    @override
    def _wait(self, unit: Unit, why: str) -> tuple[Order, str] | None:
        choice = super()._wait(unit, why)
        too_few = choice is None and unit.ammo > 0
        count("A bot could not wait on overwatch, because the weapon needs more actions", too_few)
        return choice

    @override
    def _leave(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        choice = super()._leave(unit, view)
        speed = unit.setup.speed
        taken = view.occupied | view.held
        reach = view.map.paths.reach(unit.position, unit.actions * speed, taken)
        costs = sorted(cost for tile, (cost, _) in reach.items() if tile not in view.unsafe)
        if not costs:
            count("A bot saw no way out of a building in time")
        elif choice is None:
            count("A bot could not take the first step out of a building with one action")
        else:
            count("A bot needed more than one action to get out of a building", costs[0] > speed)
            count("A bot chose between ways out that cost the same", costs.count(costs[0]) > 1)
        if view.held:
            # What would it do if it had not known about anybody at a door?
            other = super()._leave(unit, replace(view, last_known=()))
            count("A bot took another way out, because somebody held a door", choice != other)
        return choice

    def _count_kept_out(self, unit: Unit, view: View) -> None:
        if view.unsafe and unit.position not in view.unsafe:
            tempting = view.map.paths.reach(unit.position, unit.setup.speed, view.occupied)
            near = not view.unsafe.isdisjoint(tempting)
            count("A bot kept out of a building that was about to collapse", near)

    @override
    def _grenade(self, unit: Unit, view: View, chance: int) -> tuple[Order, str] | None:
        choice = super()._grenade(unit, view, chance)
        if not unit.grenades:
            return choice
        grenade = unit.grenades[0]
        friends = {friend.position for friend in view.units}
        people = friends | {enemy.position for enemy in view.enemies}
        values: list[tuple[int, int, Position]] = []
        for enemy in view.enemies:
            at = enemy.position
            if distance_squared(unit.position, at) > grenade.reach**2:
                count("A bot had an enemy too far away for a grenade")
                continue
            if not can_throw(view.map, unit.position, at):
                count("A bot could not throw a grenade at an enemy in reach")
                continue
            hurt = hurt_by(view.map, unit.position, at, grenade, people)
            if friends & hurt:
                count("A bot spared a friend", bool((friends - {unit.position}) & hurt))
                count("A bot spared whoever would have thrown the grenade", unit.position in hurt)
                continue
            caught = [other for other in view.enemies if other.position in hurt]
            kills = sum(other.hp <= grenade.damage for other in caught)
            values.append((len(caught), kills, at))
        if values and choice is None:
            count("A bot kept a grenade that was not worth it")
        if choice and isinstance(choice[0], ThrowGrenade):
            self._count_throw(choice[0].at, values, chance)
        return choice

    @staticmethod
    def _count_throw(at: Position, values: list[tuple[int, int, Position]], chance: int) -> None:
        totals = [caught + kills for caught, kills, _ in values]
        index = next(index for index, value in enumerate(values) if value[2] == at)
        caught, kills, _ = values[index]
        count("A bot threw a grenade at several enemies", caught > 1)
        count("A bot threw a grenade to kill somebody", caught == 1 and kills == 1)
        poor = totals[index] < WORTH_A_GRENADE and chance < POOR_SHOT
        count("A bot threw a grenade, because no shot was any good", poor)
        count(
            "A bot threw a grenade at the first of equal targets", totals.count(totals[index]) > 1
        )
        later = any(total < totals[index] for total in totals[:index])
        count("A bot threw a grenade at a later and better target", later)

    @override
    def _better_tile(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        self._values = {}
        choice = super()._better_tile(unit, view)
        self._count_kept_out(unit, view)
        stay = self._values[unit.position][0]
        times = Counter(value for value, _ in self._values.values())
        best = max(times)
        enough = stay + self.temper.move_gain
        if best == stay:
            count("A bot stayed on the best tile")
        elif best < enough:
            count("A bot did not move for a small gain")
        elif choice is None:
            count("A bot did not move to a better tile behind a held door")
        else:
            count("A bot moved for the smallest gain that is enough", best == enough)
            count("A bot took the first of equal tiles", times[best] > 1)
        return choice

    @override
    def _value(self, unit: Unit, tile: Position, view: View) -> tuple[int, int]:
        value = self._values[tile] = super()._value(unit, tile, view)
        slow = unit.setup.weapon.actions == view.map.rules.actions_per_turn
        half = slow and tile != unit.position and value[1] > 0
        count("A bot counted only half of a sniper's shot from another tile", half)
        count("A bot found a shot at it that was worse than its own", value[0] < 0 < value[1])
        return value

    @override
    def _advance(self, unit: Unit, view: View) -> tuple[Order, str] | None:
        self._goal_at = None
        choice = super()._advance(unit, view)
        count("A bot lost its patience", bool(view.enemies) and view.turn > PATIENCE)
        rules = view.map.rules
        slow = unit.setup.weapon.actions == rules.actions_per_turn
        if self._goal_at is None:
            gaps = [
                distance_squared(unit.position, friend.position)
                for friend in view.units
                if friend.setup.weapon.actions < rules.actions_per_turn
            ]
            at_the_end = slow and min(gaps, default=0) == SNIPER_GAP**2
            count("A bot let a sniper wait for the others at the end of the gap", at_the_end)
            return choice
        fast = any(friend.setup.weapon.actions < rules.actions_per_turn for friend in view.units)
        self._count_kept_out(unit, view)
        best = self._count_next_tiles(unit, view, self._goal_at)
        if choice and isinstance(choice[0], Move):
            count("A bot let a sniper follow the others", slow and fast)
            stopped = choice[0].path[-1] != best and choice[1] != "Trying the door"
            count("A bot stopped in front of a held door", stopped)
        return choice

    @staticmethod
    def _count_next_tiles(unit: Unit, view: View, goal: Position) -> Position:
        """Count what the tiles that somebody could move on to are worth, and return the best."""
        rules, grid = view.map.rules, view.map
        to_goal = grid.paths.reach(goal)
        reach = grid.paths.reach(unit.position, unit.setup.speed, view.avoid)
        scores: dict[Position, tuple[int, str]] = {}
        for tile in reach:
            if tile not in to_goal:
                continue
            cover, owner = grid.cover(tile, goal)
            crossable = owner is not None and grid.obstacles[owner].crossable
            high = cover >= rules.high_cover
            count("A bot did not count on a door or a low wall as high cover", high and crossable)
            low = cover >= rules.low_cover
            kind, worth = ("to low cover", 2) if low else ("without cover", 0)
            if high and not crossable:
                kind, worth = "to high cover", 3
            scores[tile] = to_goal[tile][0] - worth, kind
        if not scores:
            count("A bot found no way to its goal")
            return unit.position
        least = min(score for score, _ in scores.values())
        equal = sorted(tile for tile, (score, _) in scores.items() if score == least)
        count("A bot chose between tiles that were equally good to move on to", len(equal) > 1)
        best = equal[0]
        if best != unit.position:
            count(f"A bot moved on {scores[best][1]}")
        return best

    @override
    def _goal(self, unit: Unit, view: View) -> tuple[Position, str]:
        goal, why = super()._goal(unit, view)
        self._goal_at = goal
        here = unit.position
        near = [(tile, _nearest_open(tile, view)) for tile in view.last_known]
        beside = [place for tile, place in near if place and place != tile]
        new = [place for place in beside if place not in view.sight]
        known = [enemy.position for enemy in view.enemies]
        if not view.enemies:
            known = [tile for tile, place in near if place == tile] + new
            count("A bot went beside a place where nobody can stand", goal in new)
            count("A bot gave up on a place where nobody can stand", len(new) < len(beside))
        if known:
            nearest = distance_squared(here, goal)
            equal = sum(distance_squared(here, tile) == nearest for tile in known) > 1
            what = "enemies" if view.enemies else "last known positions"
            count(f"A bot chose between {what} at the same distance", equal)
        else:
            self._count_search(unit, view, goal)
        return goal, why

    def _count_search(self, unit: Unit, view: View, goal: Position) -> None:
        seen = view.sight | view.last_seen.keys()
        places = [_nearest_open(tile, view) or unit.position for tile in self._search]
        no_ground = any(_nearest_open(tile, view) is None for tile in self._search)
        count("A bot had no place to search, because nobody can stand on the ground", no_ground)
        index = next((index for index, tile in enumerate(places) if tile not in seen), None)
        if index is not None:
            # A bot searches six places in this order: these two, and then the four corners.
            names = ("straight across the map", "the middle of the map")
            count(f"A bot searched {(*names, *['a corner of the map'] * 4)[index]}")
            beside = places[index] != self._search[index]
            count("A bot searched beside a place where nobody can stand", beside)
            return
        ways = view.map.paths.reach(unit.position)
        unseen = [tile for tile in ways if tile not in view.sight]
        if not unseen:
            count("A bot saw every place it could search")
            return
        before = view.last_seen.get(goal, -1)
        when = " for the longest time" if before >= 0 else ""
        count(f"A bot searched where nobody had looked{when}")
        count("A bot searched upstairs", goal.level > 0)
        first = before, ways[goal][0]
        equal = sum((view.last_seen.get(tile, -1), ways[tile][0]) == first for tile in unseen)
        count("A bot chose between places to search that are equally far away", equal > 1)


def _nearest_open(place: Position, view: View) -> Position | None:
    if view.map.standable(place):
        return place
    ground = (tile for tile in view.map.floors if not tile.level and view.map.standable(tile))
    return min(ground, key=lambda tile: (distance_squared(place, tile), tile), default=None)
