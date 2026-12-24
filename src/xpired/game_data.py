"""Write what the sim engine in Rust needs to know about our maps and squads into one file.

Places are drawn in Python, because trying one out takes minutes there. The sim engine in Rust puts
them together itself. It reads from this file: the finished places, the themes, what each letter
means, the usual set of rules and the squads.
"""

import json
import pkgutil
from importlib import import_module
from typing import Any, cast

from xpired import places
from xpired.codec import encode
from xpired.drawing import BLOCKS, PARAPET, TERRAIN, WALLS, Kind
from xpired.map_data import Position
from xpired.places.place import Place
from xpired.places.theme import Theme
from xpired.rules import RULES
from xpired.scenario import ALIENS, MAX_TURNS, SOLDIERS, squads
from xpired.themes import THEMES

# A value that fits into this many columns stays on one line.
LONGEST_LINE = 100
# Everybody in the file stands here, because only a map can say where they start.
NOWHERE = Position(0, 0, 0)


def generate() -> str:
    drawn = _places()
    keys = {place: key for key, place in drawn.items()}
    data = {
        "max_turns": MAX_TURNS,
        "rules": encode(RULES),
        "units": encode(squads([NOWHERE] * len(SOLDIERS), [NOWHERE] * len(ALIENS))),
        "terrain": [encode(kind) for kind in TERRAIN.values()],
        "walls": {letter: _kind(kind) for letter, kind in WALLS.items()},
        "blocks": {letter: _kind(kind) for letter, kind in BLOCKS.items()},
        "parapet": _kind(PARAPET),
        "themes": [_theme(theme, keys) for theme in THEMES],
        "places": {key: place._asdict() for key, place in drawn.items()},
    }
    return _lines(data) + "\n"


def _places() -> dict[str, Place]:
    """Return every place by its file and its name, because two files can use the same name.

    It looks at everything that is defined in each file of `places`, so a new place needs no list.
    """
    names = [module.name for module in pkgutil.iter_modules(places.__path__)]
    return {
        f"{name}/{place.name}": place
        for name in sorted(names)
        for place in vars(import_module(f"{places.__name__}.{name}")).values()
        if isinstance(place, Place)
    }


def _kind(kind: Kind) -> dict[str, object]:
    return {**kind._asdict(), "crossable": kind.crossable, "cover": kind.cover}


def _theme(theme: Theme, keys: dict[Place, str]) -> dict[str, object]:
    """Name the places of a theme by their keys, so that each drawing is in the file only once."""
    main, others = ([keys[place] for place in group] for group in (theme.main, theme.others))
    return {**theme._asdict(), "main": main, "others": others}


def _lines(value: object) -> str:
    """Write JSON with a line for each item of whatever is too long for one line.

    So changing one place changes only a few lines of the file, and a difference in Git is easy to
    read.
    """
    text = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    if len(text) <= LONGEST_LINE:
        return text
    if isinstance(value, dict):
        fields = cast("dict[str, Any]", value).items()
        items = [f"{json.dumps(name, ensure_ascii=False)}:{_lines(item)}" for name, item in fields]
        return "{\n" + ",\n".join(items) + "\n}"
    if isinstance(value, list | tuple):
        return "[\n" + ",\n".join(map(_lines, cast("list[Any]", value))) + "\n]"
    return text
