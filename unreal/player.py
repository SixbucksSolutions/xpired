"""Plays a battle outside of the game, and plans the clicks that do the same inside."""

import random
import sys
from collections import Counter
from collections.abc import Iterator
from typing import NamedTuple

from compare import STEP, STOREY, TEAM, TILE, Box, Thing, level_of, middle_of, ours_in_danger
from outside import Outside
from view import Point, View, clear_view

# No battle has more.
MOST_TURNS = 20
# How often somebody does this when they can
USE_A_DOOR = 0.8
CLICK_ANYWHERE = 0.1
THROW_A_GRENADE = 0.3
WATCH = 0.1
# When an order brings fewer events than this, they could all be shown before the next step.
MANY_EVENTS = 12
# The middle of somebody's body, in centimeters above their feet
BELLY = 65


class Aim(NamedTuple):
    """What somebody sees who is about to throw a grenade."""

    choices: Thing
    scene: Thing
    # What the library says that it would do, or nothing before the player aims at something
    preview: Thing | None
    is_asked: bool = False


class Click(NamedTuple):
    # As the library wants it, such as {"unit": 3}
    on: Thing
    at: Point
    # The floor that has to be shown for it
    level: int = 0


def solid_boxes(scene: Thing, highest: int) -> Iterator[tuple[Thing, Box]]:
    """Return everything that a click could hit, each with a box around it.

    The boxes are a little larger than what is drawn, so a line that misses them misses the rest.
    """
    for tile in scene["tiles"]:
        if tile["at"][2] <= highest:
            x, y, z = middle_of(tile["at"], tile["height"] + tile["rise"])
            bottom = -900 if tile["at"][2] == 0 else z - 15
            yield {"tile": tile["at"]}, ((x - 100, y - 100, bottom), (x + 100, y + 100, z))
    for obstacle in scene["obstacles"]:
        if level_of("obstacles", obstacle) > highest:
            continue
        on = {"obstacle": obstacle["id"]}
        foot = obstacle["foot"] * STEP
        top = max(obstacle["top"], obstacle["foot"] + STOREY) * STEP
        for at in obstacle["tiles"]:
            x, y, _ = middle_of(at, 0)
            yield on, ((x - 100, y - 100, foot), (x + 100, y + 100, top))
        if obstacle["edge"]:
            x, y, _, axis = obstacle["edge"]
            # An open door can stand on either side of the edge.
            wide = TILE if obstacle["is_open"] else 10
            west_east, north_south = (wide, 10) if axis == 0 else (10, wide)
            far_x, far_y = (0, TILE) if axis == 0 else (TILE, 0)
            low = (x * TILE - west_east, y * TILE - north_south, foot)
            yield on, (low, (x * TILE + far_x + west_east, y * TILE + far_y + north_south, top))
    for unit in scene["units"]:
        if not unit["is_dead"]:
            x, y, z = middle_of(unit["at"], unit["height"])
            yield {"unit": unit["id"]}, ((x - 60, y - 60, z), (x + 60, y + 60, z + 220))


def kind_of(tile: Thing) -> str:
    """Say on what kind of tile a click has to hit."""
    if tile["rise"]:
        return "slopes"
    return "upper floors" if tile["at"][2] else "flat ground"


def click_on_unit(unit: Thing) -> Click:
    x, y, z = middle_of(unit["at"], unit["height"])
    # Units are never hidden, whichever floors are shown.
    return Click({"unit": unit["id"]}, (x, y, z + BELLY))


def click_on_tile(tile: Thing) -> Click:
    at = tile["at"]
    return Click({"tile": at}, middle_of(at, tile["height"] + tile["rise"] / 2), at[2])


def click_on_block(block: Thing, at: list[int]) -> Click:
    """Click on something that stands on tiles, such as a crate, where it stands on this one."""
    return Click(
        {"obstacle": block["id"]}, middle_of(at, (block["foot"] + block["top"]) / 2), at[2]
    )


def click_on_door(door: Thing) -> Click:
    x, y, level, axis = door["edge"]
    z = door["foot"] * STEP + 60
    if door["is_open"]:
        # It stands in the tile beside it, along the side that has its hinges.
        middle_x, middle_y, _ = middle_of(door["swings_into"], 0)
        at = (middle_x, y * TILE + 16, z) if axis == 0 else (x * TILE + 16, middle_y, z)
    else:
        at = (x * TILE, (y + 0.5) * TILE, z) if axis == 0 else ((x + 0.5) * TILE, y * TILE, z)
    return Click({"obstacle": door["id"]}, at, level)


class Player:
    """Plays one battle until it is over, and writes down every step for the game."""

    def __init__(self, library: Outside, battle_id: str) -> None:
        # Always the same choices, so that a mistake comes back.
        self._choose = random.Random(1)  # noqa: S311  Nobody has to be surprised
        self._library = library
        self.battle_id = battle_id
        # Who is chosen, on which floor they were last, and the highest floor that the game shows
        self._chosen = 0
        self._floor = -1
        self._highest = 0
        self.known = 0
        self.steps: list[Thing] = []
        # What the game has to write for a click, by the number of its step. The first step has the
        # number 1, because the battle has to begin before.
        self.expected: dict[int, Thing] = {}
        # What the chosen unit can do after a step, and the scene then
        self.states: dict[int, tuple[Thing | None, Thing]] = {}
        # The same for each step that aims with a grenade
        self.aims: dict[int, Aim] = {}
        self.hits: Counter[str] = Counter()

    def play(self) -> None:
        update = self._ask("update", known=0)
        self.known = update["known"]
        self._follow()
        for _ in range(MOST_TURNS):
            for unit in [choices["unit"] for choices in update["choices"]]:
                update = self._use_actions(unit, update)
                if update["is_over"]:
                    return self._go_on_after_the_end()
            # With the key and with the button
            self.steps.append(self._choose.choice([{"key": "Enter"}, {"button": "Enter"}]))
            update = self._order({"type": "end_turn"})
            if update["is_over"]:
                return self._go_on_after_the_end()
        sys.exit(f"The battle {self.battle_id} does not end.")

    def _go_on_after_the_end(self) -> None:
        """Try to give orders, which MUST do nothing."""
        scene = self._scene()
        self.states[len(self.steps)] = None, scene
        for unit in scene["units"]:
            if not unit["is_dead"]:
                self._click(scene, click_on_unit(unit), None)
                if unit["team"] == TEAM:
                    self._choose_unit(unit["id"])
        self.steps += [{"key": "Enter"}, {"key": "R"}, {"key": "Tab"}, {"button": "Enter"}]
        self.states[len(self.steps)] = None, scene

    def _use_actions(self, unit: int, update: Thing) -> Thing:
        """Let a unit do something until it has no action left. Return the last update."""
        while mine := [each for each in update["choices"] if each["unit"] == unit]:
            scene = self._scene()
            todo = self._something_to_do(scene, mine[0]) if mine[0]["actions"] else None
            if not todo:
                break
            there = next(each for each in scene["units"] if each["id"] == unit)
            self._click(scene, click_on_unit(there), None)
            self._choose_unit(unit)
            self.states[len(self.steps)] = mine[0], scene
            if mine[0]["reload"] and not mine[0]["ammo"]:
                self.steps.append(self._choose.choice([{"key": "R"}, {"button": "R"}]))
                self.hits["reloads"] += 1
                # Hit twice, it MUST count only once.
                self.steps.append({**self.steps[-1], "at_once": True})
                update = self._order({"type": "reload", "unit": unit})
                continue
            wants_to_throw = mine[0]["throws"] and self._choose.random() < THROW_A_GRENADE
            if wants_to_throw and (target := self._something_to_hit(scene, mine[0])):
                update = self._throw(scene, mine[0], *target)
                if update["is_over"]:
                    break
                continue
            if mine[0]["overwatch"] and self._choose.random() < WATCH:
                self.steps.append(self._choose.choice([{"key": "O"}, {"button": "O"}]))
                self.hits["overwatch"] += 1
                update = self._order({"type": "overwatch", "unit": unit})
                if update["is_over"]:
                    break
                continue
            asked = self._ask("click", unit=unit, on=todo.on, throwing=False)
            self._click(scene, todo, asked["order"])
            if asked["order"]:
                update = self._order(asked["order"])
            if update["is_over"]:
                break
        return update

    def _something_to_hit(self, scene: Thing, choices: Thing) -> tuple[list[int], Click] | None:
        """Find a tile for a grenade, and a click on it or on somebody or something on it."""
        tiles = {tuple(tile["at"]): tile for tile in scene["tiles"]}
        for at in self._choose.sample(choices["throws"], len(choices["throws"])):
            there = [each for each in scene["units"] if each["at"] == at and not each["is_dead"]]
            todo = click_on_unit(there[0]) if there else click_on_tile(tiles[tuple(at)])
            if block := next((each for each in scene["obstacles"] if at in each["tiles"]), None):
                # Whatever is on more than one tile means the first one that can be hit.
                if at != next(tile for tile in block["tiles"] if tile in choices["throws"]):
                    continue
                todo = click_on_block(block, at)
            others = [box for on, box in solid_boxes(scene, todo.level) if on != todo.on]
            if clear_view(todo.at, others, self._choose):
                return at, todo
        return None

    def _throw(self, scene: Thing, choices: Thing, at: list[int], todo: Click) -> Thing:
        unit = choices["unit"]
        preview = self._ask("preview", unit=unit, at=at)
        self.steps.append({"key": "G"})
        self.aims[len(self.steps)] = Aim(choices, scene, None)
        order = self._ask("click", unit=unit, on=todo.on, throwing=True)["order"]
        if order != {"type": "throw_grenade", "unit": unit, "at": at}:
            sys.exit(f"A click on {todo.on} means {order}, and not a throw to {at}.")
        is_asked = bool(ours_in_danger(scene, preview))
        self._click(scene, todo, None if is_asked else order)
        # First aim there, and only then click.
        click = self.steps.pop()
        self.expected[len(self.steps) + 2] = self.expected.pop(len(self.steps) + 1)
        self.steps += [{"aim": todo.at}, click]
        self.aims[len(self.steps) - 1] = Aim(choices, scene, preview)
        self.hits["grenades"] += 1
        if is_asked:
            self.hits["warnings"] += 1
            self.aims[len(self.steps)] = Aim(choices, scene, preview, is_asked=True)
            self.steps.append(self._choose.choice([{"key": "Y"}, {"button": "Y"}]))
        return self._order(order)

    def _something_to_do(self, scene: Thing, choices: Thing) -> Click | None:
        """Find something that this unit can do with a click."""
        tiles = {tuple(tile["at"]): tile for tile in scene["tiles"]}
        if self._choose.random() < CLICK_ANYWHERE:
            anywhere = click_on_tile(self._choose.choice(scene["tiles"]))
            if anywhere.level <= self._highest and self._view(scene, anywhere):
                return anywhere
        if choices["shots"]:
            target = self._choose.choice(choices["shots"])["target"]
            return click_on_unit(next(unit for unit in scene["units"] if unit["id"] == target))
        if choices["doors"] and self._choose.random() < USE_A_DOOR:
            door = choices["doors"][0]
            return click_on_door(next(each for each in scene["obstacles"] if each["id"] == door))
        goals = [tiles[tuple(step["to"])] for step in choices["steps"]]
        if not goals:
            return None
        # First the kind and then the tile, because most tiles are of the kind that is easy to hit.
        kind = self._choose.choice(sorted({kind_of(tile) for tile in goals}))
        return click_on_tile(self._choose.choice([tile for tile in goals if kind_of(tile) == kind]))

    def _click(self, scene: Thing, click: Click, order: Thing | None) -> None:
        for _ in range(click.level - self._highest):
            self.steps.append({"key": "PageUp"})
        self._highest = max(self._highest, click.level)
        view = self._view(scene, click)
        # As a player would, hide the floors above until nothing is in the way.
        while view is None and self._highest > click.level:
            self.steps.append({"key": "PageDown"})
            self._highest -= 1
            view = self._view(scene, click)
        # The boxes are larger than what is drawn, so straight from above there can still be a gap.
        view = view or View(click.at, 0, 85, 600)
        self.steps += [{"look": view.as_step()}, {"click": click.at}]
        self.expected[len(self.steps)] = {"on": click.on, "order": order}
        self._count(scene, click)

    def _view(self, scene: Thing, click: Click) -> View | None:
        others = [box for on, box in solid_boxes(scene, self._highest) if on != click.on]
        return clear_view(click.at, others, self._choose)

    def _count(self, scene: Thing, click: Click) -> None:
        what = "units"
        if "obstacle" in click.on:
            on = next(each for each in scene["obstacles"] if each["id"] == click.on["obstacle"])
            what = "doors" if on["edge"] else "crates and the like"
        if "tile" in click.on:
            tile = next(tile for tile in scene["tiles"] if tile["at"] == click.on["tile"])
            what = kind_of(tile)
        self.hits[what] += 1

    def _order(self, order: Thing) -> Thing:
        before = self.known
        update = self._ask("order", order=order)
        self.known = update["known"]
        if self.known - before >= MANY_EVENTS:
            # Somebody who cannot wait. As long as events are shown, this MUST do nothing.
            if "click" in self.steps[-1]:
                self.steps.append({**self.steps[-1], "at_once": True})
                self.expected[len(self.steps)] = {"order": None}
            self.steps.append({"key": "Enter", "at_once": True})
            self.steps.append({"key": "SpaceBar", "at_once": True})
        self._follow()
        return update

    def _choose_unit(self, unit: int) -> None:
        self._chosen, self._floor = unit, -1
        self._follow()

    def _follow(self) -> None:
        """Keep up with whom the game chooses, and which floor it shows then."""
        mine = [unit for unit in self._scene()["units"] if unit["team"] == TEAM]
        living: dict[int, int] = {unit["id"]: unit["at"][2] for unit in mine if not unit["is_dead"]}
        if not living:
            return
        if self._chosen not in living:
            after = [unit for unit in living if unit > self._chosen]
            self._chosen, self._floor = min(after or living), -1
        # When they stay on their floor, the player may have changed what is shown.
        if living[self._chosen] != self._floor:
            self._floor = self._highest = living[self._chosen]

    def _ask(self, what: str, **fields: object) -> Thing:
        return self._library.answer(what, battle_id=self.battle_id, team=TEAM, **fields)

    def _scene(self) -> Thing:
        return self._ask("scene", known=self.known)["scene"]
