"""What the drawings of doors and the paths to them become on a map."""

import pytest

from xpired import terrain
from xpired.battle_map import BattleMap
from xpired.drawing import to_map
from xpired.map_data import ANYTHING, EXPLOSIONS, HIGH, LOW, NORTH_EDGE, WEST_EDGE, Position
from xpired.places.farm import CHAPEL
from xpired.terrain import generate
from xpired.themes import FARM


def test_a_drawing_says_what_kind_of_door_it_has() -> None:
    blank = " " * 9
    doors = to_map("Doors", ["....", "...."], [blank, "  ( ) }  ", blank, "  <      ", blank])
    assert [o.glass for o in doors.obstacles] == [False, False, False, True]
    found = [(o.kind, o.height, o.toughness, o.starts_open) for o in doors.obstacles]
    assert found == [
        ("wooden door", HIGH, ANYTHING, False),
        ("wooden door", HIGH, ANYTHING, True),
        ("steel door", HIGH, EXPLOSIONS, False),
        ("half-glass door", LOW, ANYTHING, False),
    ]
    assert all(o.crossable for o in doors.obstacles)


def test_a_path_leads_to_a_door(monkeypatch: pytest.MonkeyPatch) -> None:
    # The only theme is now a farm that has one chapel and nothing else, so there is only one door.
    monkeypatch.setattr(terrain, "THEMES", (FARM._replace(main=(CHAPEL,), more_places=(0, 0)),))
    for seed in range(8):
        data = generate(seed).map
        (way_in,) = (o.edge for o in data.obstacles if o.starts_open is not None)
        assert way_in is not None
        x, y, _, axis = way_in
        # The tiles on both sides of the door. One is in the chapel, and the path has to lead to the
        # other.
        sides = {(x, y), (x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE))}
        inside = {(at.x, at.y) for at in data.structures[0].tiles}
        ((outside_x, outside_y),) = sides - inside
        outside = BattleMap(data).tiles[Position(outside_x, outside_y, 0)]
        assert outside.terrain in {FARM.path, FARM.road}, seed
