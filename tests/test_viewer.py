"""The browser viewer works out from the events what to show, and that has to be what is true."""

import json
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from fight_orders import random_order
from fight_setups import rough_setup
from rare_fights import Refused, rare_fights
from rust_engine import text
from xpired.battle import Battle
from xpired.dice import Dice
from xpired.events import Order, Side, UnitKilled, UnitRevealed, UnitSpotted
from xpired.games import choices_for

VIEWER = Path(__file__).parent.parent / "viewer"
ROUGH_BATTLES = 40
MOST_ORDERS = 40


# Who looks at a battle, and whether they play it. A person plays the soldiers and gets only what
# these have learned, and a recording has everything.
LOOKERS: tuple[tuple[Side, bool], ...] = (
    ("soldiers", True),
    ("soldiers", False),
    ("aliens", False),
)


def test_the_viewer_shows_what_is_true() -> None:
    """Compare what the browser would show with the battle itself, after every order.

    The browser never gets the state of a battle. It gets events, such as "unit 3 moved there", and
    works out from them where everybody is. `Battle` knows that, so the two can be compared. The
    code of the viewer is TypeScript, so a small program in Node.js runs it,
    `viewer/tests/views.ts`.
    """
    questions: list[dict[str, Any]] = []
    expected: list[Any] = []
    for battle, orders in _battles():
        # These lists grow with the battle. `counts` keeps how long they were after each order.
        news = [battle.known[side] if played else battle.events for side, played in LOOKERS]
        counts = [list(map(len, news))]
        views = [[_view(battle, side) for side, _ in LOOKERS]]
        for order in orders:
            battle.submit(order)
            counts.append(list(map(len, news)))
            views.append([_view(battle, side) for side, _ in LOOKERS])
        for number, (side, played) in enumerate(LOOKERS):
            so_far = [each[number] for each in counts]
            about = {"events": news[number], "played": played, "side": side}
            questions.append({**about, "counts": so_far})
            expected.append(json.loads(text([each[number] for each in views])))
    every = [view for views in expected for view in views]
    # This proves nothing about what never came up.
    assert any(view["markers"] for view in every)
    assert any(view["collapsing"] for view in every)
    assert any(on_overwatch for view in every for *_, on_overwatch in view["units"].values())
    assert any(is_open for view in every for _, is_open in view["obstacles"].values())
    assert any(views[-1]["tiles"] < views[0]["tiles"] for views in expected)
    for shown, views in zip(_ask_the_viewer(questions), expected, strict=True):
        for one, other in zip(shown, views, strict=True):
            # For these, the browser may show a marker or none.
            for enemy in other.pop("unclear"):
                one["markers"].pop(str(enemy), None)
            assert one == other


def _battles() -> Iterator[tuple[Battle, Iterator[Order]]]:
    for _, setup, orders in rare_fights():
        battle = Battle(setup)
        yield battle, (order for order in orders if not isinstance(order, Refused))
    for number in range(ROUGH_BATTLES):
        dice = Dice(number, "map")
        battle = Battle(rough_setup(dice))
        yield battle, _random_orders(battle, dice)


def _random_orders(battle: Battle, dice: Dice) -> Iterator[Order]:
    for _ in range(MOST_ORDERS):
        if battle.ended:
            return
        choices = [choices_for(battle, unit) for unit in battle.living(battle.active)]
        yield random_order(dice, battle, choices)


def _view(battle: Battle, side: Side) -> dict[str, object]:
    """Return what the browser should show to a side.

    Tiles are numbers, as in the events. Dictionaries with numbers have text as keys, because JSON
    knows nothing else.
    """
    grid, spotted, in_view = battle.map, battle.spotted[side], battle.sight[side]
    unclear = _unclear(battle, side)
    seen = [unit for unit in battle.units.values() if unit.alive]
    seen = [unit for unit in seen if unit.setup.side == side or unit.id in spotted]
    return {
        "turn": battle.turn,
        "active": battle.active,
        "sight": sorted(x + grid.width * (y + grid.height * level) for x, y, level in in_view),
        "units": {str(each.id): (each.position, each.hp, each.overwatch) for each in seen},
        "markers": {
            str(enemy): tile
            for enemy, tile in battle.last_known[side].items()
            if enemy not in spotted and enemy not in unclear
        },
        "obstacles": {
            str(each): (grid.obstacle_hp[each], each in grid.open_doors) for each in grid.obstacles
        },
        "unclear": sorted(unclear),
        "collapsing": sorted(battle.collapsing),
        "tiles": len(grid.tiles),
    }


def _unclear(battle: Battle, side: Side) -> set[int]:
    """List the enemies whose markers say something else than what bots know.

    A shot or a door gives an enemy away to bots, but the map gets no marker for that. Bots also
    forget an enemy who died out of view, and a person is not told.
    """
    enemies: set[int] = set()
    for event in battle.events:
        if isinstance(event, UnitRevealed) and event.side == side:
            enemies.add(event.unit)
        elif isinstance(event, UnitSpotted) and event.side == side:
            enemies.discard(event.unit)
        elif isinstance(event, UnitKilled):
            enemies.add(event.unit)
    return enemies


def _ask_the_viewer(questions: list[dict[str, Any]]) -> list[Any]:
    node = shutil.which("node")
    assert node
    done = subprocess.run(  # noqa: S603  Nothing here comes from outside
        [node, "tests/views.ts"],
        cwd=VIEWER,
        input="\n".join(map(text, questions)),
        capture_output=True,
        check=True,
        encoding="utf-8",
    )
    return [json.loads(line) for line in done.stdout.splitlines()]
