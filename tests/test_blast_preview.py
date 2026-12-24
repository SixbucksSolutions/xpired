"""What a person is shown before they throw a grenade."""

from dataclasses import replace
from pathlib import Path

import pytest

from helpers import battle, field, ground, unit, wall
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import CAREFUL, HUNTER, Bot, view_for
from xpired.dice import Dice
from xpired.events import EndTurn, Event, GrenadeExploded, ShotFired, ThrowGrenade, UnitDamaged
from xpired.games import Games, blast_of, choices_for
from xpired.map_data import HIGH, LOW, WEST_EDGE, Edge, ObstacleData, distance_squared
from xpired.scenario import new_battle
from xpired.weapons import FRAG

CENTER, BESIDE = ground(5, 5), ground(6, 5)
BETWEEN = Edge(6, 5, 0, WEST_EDGE)
THROW = ThrowGrenade(1, CENTER)


def hurt_in(events: list[Event]) -> tuple[int, ...]:
    """List who the explosion itself hurt, which comes before anything else that hurts people."""
    return tuple(sorted(event.unit for event in events if isinstance(event, UnitDamaged)))


@pytest.mark.parametrize(
    ("obstacle", "hurt"),
    [
        (wall(1, BETWEEN, HIGH, hp=99), (3,)),
        (wall(1, BETWEEN, HIGH, hp=1), (2, 3)),
        (wall(1, BETWEEN, LOW, hp=99), (2, 3)),
    ],
    ids=["holds", "breaks", "low"],
)
def test_the_preview_is_what_the_explosion_does(
    obstacle: ObstacleData, hurt: tuple[int, ...]
) -> None:
    # Unit 3 is a friend on the other side of the middle.
    fight = battle(
        field(obstacle),
        unit(1, "soldiers", ground(5, 1)),
        unit(2, "aliens", BESIDE),
        unit(3, "soldiers", ground(4, 5)),
    )
    assert 2 in fight.spotted["soldiers"]
    blast = blast_of(fight, THROW)
    assert blast.units == hurt
    assert (BESIDE in blast.tiles) == (2 in hurt)
    assert hurt_in(fight.submit(THROW)) == hurt


def test_the_preview_does_not_tell_that_somebody_unseen_is_there() -> None:
    def fight(hidden_x: int) -> Battle:
        return battle(
            field(),
            unit(1, "soldiers", ground(5, 1), sight=4),
            unit(2, "aliens", ground(hidden_x, 7)),
        )

    near, far = fight(5), fight(11)
    assert not near.spotted["soldiers"]
    assert blast_of(near, THROW) == blast_of(far, THROW)
    assert ground(5, 7) in blast_of(near, THROW).tiles
    assert hurt_in(near.submit(THROW)) == (2,)


def test_only_a_throw_that_is_offered_has_a_preview() -> None:
    fight = battle(
        field(),
        unit(1, "soldiers", ground(1, 5)),
        replace(unit(3, "soldiers", ground(1, 7)), grenades=()),
        unit(2, "aliens", ground(5, 7)),
    )
    offered = set(choices_for(fight, fight.units[1]).throws)
    for tile in sorted(fight.map.tiles):
        if tile in offered:
            assert tile in blast_of(fight, ThrowGrenade(1, tile)).tiles
        else:
            with pytest.raises(IllegalOrderError):
                blast_of(fight, ThrowGrenade(1, tile))
    assert offered
    assert len(offered) < len(fight.map.tiles)
    # Somebody without a grenade, an enemy, and nobody at all.
    for number in (3, 2, 9):
        with pytest.raises(IllegalOrderError):
            blast_of(fight, ThrowGrenade(number, CENTER))
    fight.submit(EndTurn())
    with pytest.raises(IllegalOrderError):
        blast_of(fight, THROW)


def test_asking_for_a_preview_changes_nothing(tmp_path: Path) -> None:
    asked, quiet = Games(tmp_path / "asked"), Games(tmp_path / "quiet")
    for games in (asked, quiet):
        (tmp_path / ("asked" if games is asked else "quiet")).mkdir()
        games.start(3)
    save = tmp_path / "asked" / "1.jsonl"
    before = asked.load(1)
    saved = save.read_bytes()
    throws = [ThrowGrenade(each.unit, tile) for each in before.choices for tile in each.throws]
    assert throws
    for throw in throws[::20]:
        asked.preview(1, throw)
    assert asked.load(1) == before
    assert save.read_bytes() == saved
    # The dice have not moved either.
    fired = 0
    for order in (throws[0], *[EndTurn()] * 6):
        update = asked.give(1, order)
        assert update == quiet.give(1, order)
        fired += sum(isinstance(event, ShotFired) for event in update.events)
        if update.over:
            break
    assert fired


def test_previews_hold_in_whole_battles() -> None:
    dice = Dice(1, "map")
    explosions = hurt = 0
    for seed in range(12):
        fight = Battle(new_battle(seed))
        bots = {"soldiers": Bot(fight.setup, "soldiers", CAREFUL)}
        bots["aliens"] = Bot(fight.setup, "aliens", HUNTER)
        while not fight.ended:
            for soldier in fight.living("soldiers") if fight.active == "soldiers" else ():
                throws = choices_for(fight, soldier).throws
                if not throws or fight.turn < 3:
                    continue
                people = [each.position for each in fight.units.values() if each.alive]
                near = [
                    tile
                    for tile in throws
                    if any(distance_squared(tile, person) <= FRAG.blast for person in people)
                ]
                at = near or throws
                throw = ThrowGrenade(soldier.id, at[dice.roll(0, len(at) - 1)])
                blast = blast_of(fight, throw)
                inside = {each.id for each in fight.units.values() if each.alive}
                inside = {each for each in inside if fight.units[each].position in blast.tiles}
                known = {each.id for each in fight.living("soldiers")} | fight.spotted["soldiers"]
                events = fight.submit(throw)
                [explosion] = [each for each in events if isinstance(each, GrenadeExploded)]
                assert explosion.tiles == blast.tiles
                assert set(hurt_in(events)) == inside
                assert set(blast.units) == inside & known
                explosions += 1
                hurt += len(inside)
                break
            if fight.ended:
                break
            order, why = bots[fight.active].next_order(view_for(fight, fight.active))
            fight.submit(order, why)
    assert min(explosions, hurt) > 10


def test_a_preview_can_be_sent() -> None:
    fight = battle(field(), unit(1, "soldiers", ground(5, 1)), unit(2, "aliens", ground(5, 5)))
    sent = codec.encode(blast_of(fight, THROW))
    assert sent["units"] == [2]
    assert [5, 5, 0] in sent["tiles"]
