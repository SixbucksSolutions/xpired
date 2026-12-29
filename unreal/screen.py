"""Check that the finished game shows what there is to show, and that a click hits what it seems to.

build.py asks this after every build, because no other test sees what Unreal shows. The game gets a
file with steps, and after each event it writes down everything that stands on its screen
(BattleChecker.h). A program outside asks the same library for the scene at that moment, and
compare.py compares the two.
"""

import json
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import count, product
from math import dist
from pathlib import Path
from typing import Any

from battles import (
    FOR_TESTS,
    LOAD_LIMIT_MS,
    PANIC,
    expect_no_seed,
    write_longest_battles,
    write_saves,
)
from compare import (
    COVER_HEIGHT,
    SIDES,
    TEAM,
    TO_COVER,
    Colors,
    ScreenError,
    Thing,
    around,
    check_aim,
    check_colors,
    check_no_and_back,
    check_question,
    check_state,
    compare,
    expect,
    middle_of,
)
from contrast import HIGHEST_CONTRAST
from outside import Outside
from pictures import (
    FIGURES,
    OUT_OF_VIEW,
    TEXTS,
    THINGS,
    Contrasts,
    check_picture,
    find_moments,
    find_somebody_who_aims,
    steps_for,
)
from player import BELLY, Player
from programs import ENGINE, SAVED, UNREAL, build_library, play
from view import View

FOLDER = SAVED / "screen"
PLAYERS = {"soldiers": "person", "aliens": "hunter_bot"}
# Somebody plays these with clicks from the beginning until they are over. The rough ones are small,
# and full of stairs, ladders, doors and slopes.
# The others are of the usual size.
PLAYED = ("seed", "rough")
# For each key, which number of the view it changes, as in `Done.view`, and in which direction. The
# camera looks east, so forward is X, and right is Y.
CAMERA_KEYS = {
    "W": (0, 1),
    "S": (0, -1),
    "D": (1, 1),
    "A": (1, -1),
    "E": (2, 1),
    "Q": (2, -1),
    "Z": (3, 1),
    "X": (3, -1),
    "MouseScrollUp": (4, -1),
    "MouseScrollDown": (4, 1),
}
START_VIEW = View((2000, 2000, 0), 0, 40, 2000)
CAMERA_SHAKE = 0.01
# How high somebody is, in centimeters, and how high they have to be at least in a picture
HEIGHT_OF_SOMEBODY = 130
LEAST_PIXELS = 40
# From where the camera looks when a battle begins, in centimeters. The first one is the usual one.
# When something is in the way there, it takes one of the others.
USUAL_DISTANCES = (2600, 2200, 3000)
# In seconds. The camera needs 0.35, and a shot is shown for 0.9 after that.
LONG_ENOUGH_TO_GLIDE = 0.8
SHORTER_THAN_AN_EVENT = 0.1
ENOUGH_FROM_THE_DARK = 3
# How often to look in a battle where everybody is who can be chosen
MOMENTS_TO_CHOOSE = 8
# A pixel in a window of 1280 x 720
IN_THE_FIRST_BUTTON = (100, 632)
# How often each of the longest battles is loaded. The fastest try counts, because other programs on
# the computer can make one slower and never faster.
TRIES = 3
# In the year 2100, in milliseconds as in a save
LONG_FROM_NOW = 4_102_444_800_000
WINDOW = "-windowed -ResX=1280 -ResY=720"
# The right half of the monitor on which we show the game, and a small window. Every text has to fit
# into both.
LARGE = (1720, 1440)
PICTURE_SIZES = [LARGE, (1280, 720)]


@dataclass
class Done:
    """What the game wrote for one step."""

    screens: list[Thing] = field(default_factory=list[Thing])
    click: Thing = field(default_factory=dict[str, Any])
    # In milliseconds. This is what somebody feels who plays.
    longest_frame: float | None = None
    # Of the camera: the two numbers of its middle, its yaw, its pitch and its distance
    view: list[float] = field(default_factory=list[float])
    # Where it goes, and what hides whom from there, such as {"units 3": "obstacles 7"}
    goal: View | None = None
    # The same before the rest of the events is shown
    first_goal: View | None = None
    hidden: dict[str, str] = field(default_factory=dict[str, str])
    # The highest floor that is shown right after the step, when its events are not over yet
    level: int = 0
    # How long the camera has looked for a view at most so far, in milliseconds
    longest_search: float = 0
    # The newest line that the player can read
    line: str = ""
    # What the player can do when everything is shown
    state: Thing = field(default_factory=dict[str, Any])
    # Where the texts are in a picture
    plates: list[tuple[int, int, int, int]] = field(default_factory=list[Any])


def options_for(wide: int, high: int) -> str:
    """Return the options with which the game takes pictures of this size.

    Windows makes a window smaller when it does not fit on the monitor, and its picture gets smaller
    too. So the large pictures are drawn without a window. The small ones have one, as a player has.
    """
    without_a_window = " -RenderOffscreen" if (wide, high) == LARGE else ""
    return f"-windowed -ResX={wide} -ResY={high}{without_a_window}"


def load(battle_id: str, **more: int) -> Thing:
    return {"battle_id": battle_id, "players": PLAYERS, **more}


def run_steps(name: str, steps: list[Thing], options: str, saves: Path | None = None) -> list[Done]:
    """Let the game do the steps, and return what it wrote for each."""
    folder = FOLDER / name
    folder.mkdir()
    asked, report, log = folder / "steps.jsonl", folder / "report.jsonl", folder / "game.log"
    asked.write_text("".join(json.dumps(step) + "\n" for step in steps), encoding="utf-8")
    files = f'-Steps="{asked}" -Report="{report}" -Saves="{saves or FOLDER / "saves"}"'
    code = play(f"{files} {options}", log)
    done = [Done() for _ in steps]
    lines = report.read_text(encoding="utf-8").splitlines() if report.exists() else []
    for each in map(json.loads, lines):
        number: int = each.pop("step")
        step = done[number]
        if "screen" in each:
            step.screens.append(each["screen"])
        else:
            step.click = each.get("click", step.click)
            step.state = each.get("state", step.state)
            step.plates = each.get("picture", {}).get("plates", step.plates)
            if after := each.get("after"):
                step.longest_frame, step.view = after["longest_frame_ms"], after["view"]
                step.line, step.level = after["line"], after["highest_level"]
                step.longest_search = after["longest_search_ms"]
            if there := each.get("state") or each.get("after"):
                x, y, z, yaw, pitch, distance = there["goal"]
                step.goal, step.hidden = View((x, y, z), yaw, pitch, distance), there["hidden"]
                step.first_goal = step.first_goal or step.goal
    if code or any(step.longest_frame is None for step in done):
        sys.exit(f"The game ended with {code} before the last step. {log} says why.")
    # Unreal goes on after some mistakes in our code. The player only sees that it takes longer, or
    # that something is missing.
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if ": Error: " in line or "LogJson: Warning: " in line:
            sys.exit(f"The game wrote an error into {log}: {line}")
    return done


def check_battle(library: Outside, battle_id: str, screens: list[Thing], colors: Colors) -> None:
    """Compare every screen of a battle with the scene outside. The battle has to be open."""
    about = {"battle_id": battle_id, "team": TEAM}
    changes = library.answer("changes", **about, known=0)["changes"]
    for screen in screens:
        shown = screen["shown"]
        now = library.answer("scene", **about, known=shown)
        try:
            compare(screen, now["scene"], changes[shown - 1]["event"], colors)
            turn = now["turn"] and f"Turn {now['turn']['number']} of the {now['turn']['team']}"
            expect(screen["turn"] == (turn or ""), f"it says {screen['turn']!r}, and not {turn!r}")
            text = changes[shown - 1]["text"]
            # The battle was opened there, and nobody has to be told what was before.
            is_told = shown == screens[0]["shown"] or text is None or screen["line"] == text
            expect(is_told, f"it says {screen['line']!r}, and not {text!r}")
            if screen["is_busy"]:
                early = [screen["supplies"], screen["news"], *(x["odds"] for x in screen["labels"])]
                expect(not any(early), f"it says {early} while events are shown")
        except ScreenError as wrong:
            sys.exit(
                f"After {shown} events of the battle {battle_id}, the screen is wrong: {wrong}"
            )


def check_saved_battles(library: Outside, battles: list[str], colors: Colors) -> None:
    """Show each saved battle event by event."""
    steps: list[Thing] = []
    for battle_id in battles:
        steps += [{"begin": {"load": load(battle_id)}}, {"show_at": 1}, {"show_later": True}]
    done = run_steps("saved", steps, f"{WINDOW} -RenderOffscreen")
    events = 0
    for first, battle_id in zip(count(0, 3), battles, strict=False):
        library.answer("load", **load(battle_id))
        known = library.answer("update", battle_id=battle_id, team=TEAM, known=0)["known"]
        screens = done[first + 1].screens + done[first + 2].screens
        if [screen["shown"] for screen in screens] != list(range(1, known + 1)):
            sys.exit(f"The game did not show every event of the battle {battle_id}.")
        check_battle(library, battle_id, screens, colors)
        if done[first + 1].state["news"]:
            sys.exit(f"After one event, the game says how the battle {battle_id} ends.")
        events += known
    print(f"The screen was right after each of {events} events in {len(battles)} saved battles.")


def check_clicks(library: Outside, battles: list[str], colors: Colors) -> None:
    """Play some battles with clicks. For each, the camera is somewhere else, and mostly low."""
    steps: list[Thing] = []
    played: list[tuple[int, Player]] = []
    for battle_id in battles:
        library.answer("load", **load(battle_id, orders=0))
        player = Player(library, battle_id)
        player.play()
        played.append((len(steps), player))
        steps += [{"begin": {"load": load(battle_id, orders=0)}}, *player.steps]
    # In a window, as for a player
    done = run_steps("clicks", steps, WINDOW)
    hits: Counter[str] = Counter()
    ends: Counter[str] = Counter()
    events = 0
    for first, player in played:
        for number, expected in player.expected.items():
            clicked = done[first + number].click
            if any(clicked[what] != value for what, value in expected.items()):
                sys.exit(f"Step {first + number} clicked {clicked}, and not {expected}.")
        hits += player.hits
        mine = done[first : first + len(player.steps) + 1]
        screens = [screen for step in mine for screen in step.screens]
        if screens[-1]["shown"] != player.known:
            sys.exit(f"The game showed {screens[-1]['shown']} events, and not {player.known}.")
        check_states(player, done[first:])
        library.answer("load", **load(player.battle_id))
        check_battle(library, player.battle_id, screens, colors)
        events += len(screens)
        # What the game says at the end is the text of the last event.
        news = done[first + len(player.steps)].state["news"]
        if news != screens[-1]["line"]:
            sys.exit(f"After the end, the game says {news!r}, and not {screens[-1]['line']!r}.")
        ends[news] += 1
    print("Ends: " + ", ".join(f"{number} times {what!r}" for what, number in ends.most_common()))
    print("Clicks: " + ", ".join(f"{number} on {what}" for what, number in hits.most_common()))
    print(f"Each hit the right thing, and the screen was right after each of {events} events.")
    check_what_was_saved(library, battles)
    say_how_long(steps, done)


def check_states(player: Player, done: list[Done]) -> None:
    """Check what the player could do after each click on a unit, and after the end."""
    for number, (choices, scene) in player.states.items():
        try:
            check_state(done[number].state, choices, scene)
        except ScreenError as wrong:
            sys.exit(f"In step {number} of the battle {player.battle_id}, {wrong}")
    for number, aim in player.aims.items():
        try:
            check_aim(done[number].state, *aim[:3], is_asked=aim.is_asked)
        except ScreenError as wrong:
            sys.exit(f"In step {number} of the battle {player.battle_id}, {wrong}")


def check_what_was_saved(library: Outside, battles: list[str]) -> None:
    """Open what the game has saved outside of it, and check that this is the same battle."""
    saved = Outside(FOLDER / "saves")
    for battle_id in battles:
        checked = [each.answer("check", battle_id=battle_id) for each in (saved, library)]
        if checked[0]["orders"] != checked[1]["orders"] or checked[0]["log"] != "yes":
            sys.exit(f"The game has saved {checked[0]}, and not {checked[1]}.")
        known: list[Thing] = []
        for each in (saved, library):
            each.answer("load", **load(battle_id))
            known.append(each.answer("update", battle_id=battle_id, team=TEAM, known=0))
        if known[0] != known[1] or not known[0]["is_over"]:
            sys.exit(f"The game has saved another battle than {battle_id}, or not its end.")
    saved.close()
    print(f"Opened outside of the game, {len(battles)} saves have the same battles to their ends.")


def message_of(library: Outside, request: Thing) -> str:
    """Return what the player has to read about something that does not work."""
    return json.loads(library.ask(json.dumps(request)))["problem"]["message"]


def check_after_a_panic(battle_id: str) -> None:
    """Let the library panic, and go on with one click on a button."""
    build_library("--features", "panics-for-tests")
    end = {"button": "Enter"}
    begin = {"begin": {"load": load(battle_id, orders=0)}}
    # Only an order writes a save, and the button loads the newest one.
    steps = [begin, end, {"begin": PANIC}, end, {"button": "L"}, end]
    done = run_steps("panic", steps, f'{WINDOW} -Adapter="{FOR_TESTS}"')
    _, before, crashed, refused, loaded, went_on = done
    if not crashed.line.startswith("The game hit a mistake") or crashed.screens or refused.screens:
        sys.exit(f"After a panic, the player reads {crashed.line!r}.")
    expect_to_begin_well(loaded)
    # The labels and the frames are in no order.
    for each in (loaded, before):
        for name in ("labels", "steps"):
            each.state[name].sort(key=json.dumps)
        # A battle that has just been loaded has nothing that happened last.
        each.state["buttons"] = [key for key in each.state["buttons"] if key != "J"]
        # The camera was wherever the aliens did something last.
        for name in ("texts", "goal", "hidden"):
            del each.state[name]
    if loaded.state != before.state or loaded.screens[-1]["shown"] != before.screens[-1]["shown"]:
        sys.exit("After a panic, the button loads something else than the last save.")
    if not went_on.screens:
        sys.exit("After a panic, the battle does not go on.")
    print("After a panic, one click on a button goes on with the last save.")


def checksum_of(text: bytes) -> bytes:
    return sha256(text).hexdigest().encode()


def make_newest(battle_id: str, saved_at: int, version: int | None = None) -> None:
    """Write another time into a save, and another version of the format if there is one."""
    for folder in ("saves", "outside"):
        save = FOLDER / folder / battle_id / "save.jsonl"
        *above, last = save.read_bytes().splitlines(keepends=True)
        before = b"".join(above)
        if version is not None:
            above[0] = b'{"format":%d}\n' % version
        above[1] = re.sub(rb'"saved_at":\d+', b'"saved_at":%d' % saved_at, above[1])
        after = b"".join(above)
        # With the checksum of the new bytes. Otherwise, the save would be damaged.
        save.write_bytes(after + last.replace(checksum_of(before), checksum_of(after)))


def expect_a_question(step: Done) -> None:
    if "could not be saved" not in step.state["news"] or "Y" not in step.state["buttons"]:
        sys.exit("Nobody asks the player before something is lost.")
    if step.screens:
        sys.exit("A new battle begins before the player has agreed to lose the old one.")
    try:
        check_question(step.state)
        check_no_and_back(step.state, is_aiming=False, is_asked=True)
    except ScreenError as wrong:
        sys.exit(f"When the game asks before something is lost, {wrong}")


def check_what_does_not_work(library: Outside, battle_id: str, old: str) -> None:
    """Load an old save, lose a battle that cannot be written, and load the last good save."""
    make_newest(old, LONG_FROM_NOW + 1, version=1)
    begin = {"load": load(battle_id, orders=0)}
    end = {"key": "Enter"}
    # The library writes a new save into a file with this name first, and a folder has the name now.
    blocked = FOLDER / "saves" / battle_id / "save.tmp"
    blocked.mkdir()
    steps = [{"begin": begin}, {"begin": {"load": load(old)}}, end, {"key": "N"}, end]
    # N means no while the game asks, and Esc means back.
    steps += [{"key": "Escape"}, {"button": "N"}, {"key": "Escape"}, {"key": "Escape"}]
    steps += [{"button": "N"}, {"button": "Y"}, {"button": "L"}]
    done = run_steps("trouble", steps, WINDOW)
    blocked.rmdir()
    message = message_of(library, {"load": load(old)})
    if "older version" not in message or done[1].line != message:
        sys.exit(f"Of an old save, the player reads {done[1].line!r}, and not {message!r}.")
    _, _, lost, asked, went_on, stays, no, again, back, once_more, new, loaded = done
    if "could not be saved" not in lost.state["news"]:
        sys.exit("Nobody tells the player that the battle could not be saved.")
    for each in (asked, stays, again, once_more):
        expect_a_question(each)
    for each in (no, back):
        # It still says that the battle could not be saved, but does not ask any more.
        if each.screens or "Y" in each.state["buttons"] or "Quit" not in each.state["texts"]:
            sys.exit("The player says no, and the question does not go away.")
    if not went_on.screens or "Y" in went_on.state["buttons"]:
        sys.exit("The battle does not go on when the player does not want to lose it.")
    if not new.screens or new.state["news"]:
        sys.exit("No new battle begins, although the player has agreed.")
    if not loaded.screens:
        sys.exit(
            f"The newest save is an old one, and the button does not load the next: {loaded.line}"
        )
    print("What does not work is told to the player, and nothing is lost before they agree.")


def check_pictures(library: Outside, large: list[str], small: list[str]) -> None:
    """Take pictures in the battles that the game has just played."""
    worst = Contrasts(*[(HIGHEST_CONTRAST, "nothing")] * 4)
    try:
        loads = [load(each) for each in large]
        found = find_moments(library, loads, [load(each) for each in small])
        moments = [*found, find_somebody_who_aims(library, loads)]
        for wide, high in PICTURE_SIZES:
            files = [FOLDER / f"{moment.name}-{wide}x{high}.png" for moment in moments]
            steps: list[Thing] = []
            for moment, file in zip(moments, files, strict=True):
                steps += steps_for(moment, {"load": load(moment.battle_id)}, file)
            done = run_steps(f"pictures-{high}", steps, options_for(wide, high))
            taken = [each for step, each in zip(steps, done, strict=True) if "picture" in step]
            for file, moment, each in zip(files, moments, taken, strict=True):
                seen = check_picture(file, moment, each.plates, (wide, high))
                worst = Contrasts(*map(min, worst, seen, strict=True))
        for (least, what), limit in zip(worst, (FIGURES, THINGS, OUT_OF_VIEW, TEXTS), strict=True):
            print(f"The worst contrast is {least:.1f} to 1, between {what}. It needs {limit:g}.")
            expect(least >= limit, f"{what} have a contrast of only {least:.1f} to 1")
    except ScreenError as wrong:
        sys.exit(f"The pictures are wrong: {wrong}")
    print(f"Look at the pictures in {FOLDER}.")


def check_camera(battle_id: str) -> None:
    """Check that each key moves the camera to where BattleHud.cpp tells the player."""
    steps: list[Thing] = [{"begin": {"load": load(battle_id)}}]
    for key in CAMERA_KEYS:
        steps += [{"look": START_VIEW.as_step()}, {"hold": key}]
    done = run_steps("camera", steps, WINDOW)
    for (key, (number, direction)), before, after in zip(
        CAMERA_KEYS.items(), done[1::2], done[2::2], strict=True
    ):
        moved = [there - here for here, there in zip(before.view, after.view, strict=True)]
        others = [each for at, each in enumerate(moved) if at != number]
        if moved[number] * direction <= 0 or any(abs(each) > CAMERA_SHAKE for each in others):
            sys.exit(f"The key {key} moved the camera by {moved}.")
    print("The keys of the camera move it where they should.")


def seen_last(changes: list[Thing]) -> list[list[int]]:
    """Return the positions that somebody has to see to understand what happened last."""
    for change in reversed(changes):
        # Where somebody goes out of view, there is nothing to see.
        if change["where"] and change["event"]["type"] != "unit_lost":
            return change["where"]
    return []


def expect_to_see(where: list[Any], scene: Thing, step: Done, size: tuple[int, int]) -> None:
    """Check that the camera goes to where each position is on the screen, large, and not hidden."""
    if step.goal is None:
        sys.exit("The game does not say where the camera goes.")
    tiles = {tuple(tile["at"]): tile for tile in scene["tiles"]}
    for at in where:
        tile = tiles[tuple(at)]
        x, y, z = middle_of(at, tile["height"] + tile["rise"] / 2)
        middle = (x, y, z + BELLY)
        there = next((unit for unit in scene["units"] if unit["at"] == at), None)
        name = f"{there['name']} on {at}" if there else f"the tile {at}"
        if not step.goal.on_screen(middle, size):
            sys.exit(f"The camera goes to {step.goal}, and does not show {name}.")
        if step.goal.pixels_per_centimeter(middle, size[0]) * HEIGHT_OF_SOMEBODY < LEAST_PIXELS:
            sys.exit(f"The camera goes to {step.goal}, and {name} is too small there.")
        if there and (in_the_way := step.hidden.get(f"units {there['id']}")):
            sys.exit(f"The camera goes to {step.goal}, where {in_the_way} hides {name}.")


def expect_to_begin_well(begun: Done) -> None:
    """Check the first picture of a battle: who is chosen is in its middle, with a lot around."""
    if not begun.screens or begun.goal is None:
        sys.exit("No battle has begun.")
    screen, goal = begun.screens[-1], begun.goal
    name = begun.state["supplies"].partition(":")[0]
    # After two spaces, the label goes on with the floor and the like.
    thing = next(each["thing"] for each in screen["labels"] if each["label"].split("  ")[0] == name)
    body = [
        piece
        for piece in screen["pieces"]
        if f"{piece['list']} {piece['key']}" == thing and not piece["is_outline"]
    ]
    low, high = around(body)
    middle = [(low[axis] + high[axis]) / 2 for axis in (0, 1)]
    if dist(goal.middle[:2], middle) > 1 or goal.distance not in USUAL_DISTANCES:
        sys.exit(f"A battle begins at {goal}, but {name} is at {middle}.")
    if thing in begun.hidden:
        sys.exit(f"When a battle begins, {begun.hidden[thing]} hides {name}.")


def check_what_the_camera_shows(library: Outside, battle_id: str, orders: list[Thing]) -> None:
    """Give all orders of a battle, and check that the camera shows what happens."""
    # The player moves the camera while the first soldier walks, and then wants to see the rest.
    # It goes so far that the soldier is out of the picture, or the key would have nothing to do.
    by_hand: list[Thing] = [
        {"hold": "D", "seconds": 2, "at_once": True},
        {"key": "J"},
        {"key": "F"},
        {"key": "F"},
    ]
    begin = {"begin": {"load": load(battle_id, orders=0)}}
    first, *others, last = [{"order": order} for order in orders]
    for wide, high in PICTURE_SIZES:
        file = FOLDER / f"last-shot-{wide}x{high}.png"
        at_the_end = [
            {"wait": LONG_ENOUGH_TO_GLIDE, "at_once": True},
            {"picture": str(file), "at_once": True},
            {"wait": 0},
            {"picture": str(FOLDER / f"end-{wide}x{high}.png")},
        ]
        # Moved again, the camera MUST still go to what the next order brings.
        moved: list[Thing] = [{"hold": "D", "seconds": 1}, others[0]]
        steps = [begin, first, *by_hand, *moved, *others[1:], last, *at_the_end]
        done = run_steps(f"camera-{high}", steps, options_for(wide, high))
        _, _, held, again, roofs, no_roofs, _, *rest = done
        library.answer("load", **load(battle_id, orders=0))
        about = {"battle_id": battle_id, "team": TEAM}
        known = library.answer("update", **about, known=0)["known"]
        scene: Thing = {}
        changes: list[Thing] = []
        # After the first order, the camera is moved by hand, and only the key makes it go there.
        for order, step in zip(orders, [again, *rest], strict=False):
            before, known = known, library.answer("order", **about, order=order)["known"]
            scene = library.answer("scene", **about, known=known)["scene"]
            changes = library.answer("changes", **about, known=before)["changes"]
            expect_to_see(seen_last(changes), scene, step, (wide, high))
        # Only the shot, before it hurts anybody
        shot = next(each for each in changes if each["event"]["type"] == "shot_fired")
        expect_to_see(shot["where"], scene, rest[-4], (wide, high))
        if not rest[-1].state["news"] or not rest[-1].plates:
            sys.exit("The game does not say how the battle has ended.")
        if held.goal != held.first_goal or held.goal == again.goal:
            sys.exit("The camera does not stay where the player has moved it.")
        levels = [each.state["highest_level"] for each in (again, roofs, no_roofs)]
        if not levels[0] == levels[2] < levels[1]:
            sys.exit(f"The key for the roofs shows the floors up to {levels}.")
    print(f"The camera shows what happens after each of {len(orders)} orders, and the last shot.")


def check_the_floors(battle_id: str) -> None:
    """Let somebody on a roof shoot, while the chosen soldier is on the ground."""
    steps = [
        {"begin": {"load": load(battle_id, orders=0)}},
        {"order": {"type": "shoot", "unit": 3, "target": 8}},
        # The order comes first and shows nothing, and the shot 0.15 seconds later. The camera
        # needs 0.35 seconds to get there, and only then do the 0.9 seconds to read begin.
        {"wait": 0.6, "at_once": True},
        {"wait": 0.6, "at_once": True},
        # What a step has done is written down when the next one begins.
        {"wait": 0, "at_once": True},
        {"wait": 0},
    ]
    before, _, _, there, _, after = run_steps("floors", steps, WINDOW)
    levels = [before.state["highest_level"], there.level, after.state["highest_level"]]
    if levels != [0, 1, 0]:
        sys.exit(
            f"Before, while and after somebody on a roof acts, it shows floors up to {levels}."
        )
    if "fires" not in there.line:
        sys.exit(f"Nobody has time to read about the shot, because this follows: {there.line}")
    print("The roof is shown while something happens there, and hidden again after it.")


def aim_at(tile: Thing, what: str = "aim") -> list[Thing]:
    """Return the steps that look at a tile from above, and aim or click there."""
    point = middle_of(tile["at"], tile["height"] + tile["rise"] / 2)
    return [{"look": View(point, 0, 85, 1500).as_step()}, {what: point}]


def check_a_collapse(library: Outside, battle_id: str) -> None:
    """Bring a building down with a grenade from a click, with people in it, on it and beside it."""
    library.answer("load", **load(battle_id, orders=0))
    about = {"battle_id": battle_id, "team": TEAM}
    update = library.answer("update", **about, known=0)
    before = library.answer("scene", **about, known=update["known"])["scene"]
    choices = min(update["choices"], key=lambda each: each["unit"])
    unit = choices["unit"]
    previews = [
        (at, library.answer("preview", **about, unit=unit, at=at)) for at in choices["throws"]
    ]
    at, danger = next(each for each in previews if each[1]["buildings"])
    safe_at, safe = next(each for each in previews if not each[1]["buildings"])
    elsewhere = next(t["at"] for t in before["tiles"] if t["at"] not in choices["throws"])
    tiles = {tuple(tile["at"]): tile for tile in before["tiles"]}
    pictures = {size: FOLDER / f"collapse-{size[0]}x{size[1]}.png" for size in PICTURE_SIZES}
    for (wide, high), file in pictures.items():
        begin = [{"begin": {"load": load(battle_id, orders=0)}}, {"key": "G"}]
        click = aim_at(tiles[tuple(at)], "click")
        # A second click MUST NOT count as an answer. Then the player thinks again.
        asked = [*click, {**click[1], "at_once": True}, {"key": "G"}, {"key": "G"}, *click]
        # With N and once with Esc, only the question goes away. Another time, Esc ends the aiming.
        asked += [{"key": "N"}, click[1], {"button": "N"}, click[1], {"key": "Escape"}]
        asked += [{"key": "Escape"}, {"key": "G"}, *click]
        end = [{"key": "Y"}, {"picture": str(file)}, {"key": "Enter"}]
        steps = [
            *begin,
            *(step for each in (safe_at, elsewhere, at) for step in aim_at(tiles[tuple(each)])),
            *asked,
            *end,
        ]
        done = run_steps(f"collapse-{high}", steps, options_for(wide, high))
        _, start, _, on_safe, _, on_nothing, _, on_danger, _, clicked, twice, no, again, *more = (
            done
        )
        _, third, with_n, fourth, with_button, fifth, with_escape, stopped, *_ = more
        try:
            check_aim(start.state, choices, before, None)
            check_aim(on_safe.state, choices, before, safe)
            check_aim(on_nothing.state, choices, before, None)
            check_aim(on_danger.state, choices, before, danger)
            for each in (with_n, with_button, with_escape):
                check_aim(each.state, choices, before, danger)
            check_state(stopped.state, choices, before)
            for each in (clicked, twice, third, fourth, fifth, done[-4]):
                check_aim(each.state, choices, before, danger, is_asked=True)
                expect(each.click["order"] is None, "it throws before the player has agreed")
            check_state(no.state, choices, before)
            check_aim(again.state, choices, before, None)
        except ScreenError as wrong:
            sys.exit(f"Before a building collapses, {wrong}")
        library.answer("load", **load(battle_id, orders=0))
        order = {"type": "throw_grenade", "unit": unit, "at": at}
        thrown = library.answer("order", **about, order=order)
        warned = library.answer("scene", **about, known=thrown["known"])["scene"]
        fallen = library.answer("order", **about, order={"type": "end_turn"})
        after = library.answer("scene", **about, known=fallen["known"])["scene"]
        check_who_dies(before, warned, after)
        screens = [screen for step in done for screen in step.screens]
        if screens[-1]["shown"] != fallen["known"]:
            sys.exit(f"The game showed {screens[-1]['shown']} events, and not {fallen['known']}.")
        check_battle(library, battle_id, screens, defaultdict(set))
        if done[-3].state["news"] or "Y" in done[-3].state["buttons"]:
            sys.exit("After the throw, the game still asks.")
    print("A building collapses after a click and a warning. Whoever was in it or on it is dead.")


def check_nobody_is_asked(library: Outside, battle_id: str) -> None:
    """Bring down a building in which there are only enemies. Another soldier looks first."""
    library.answer("load", **load(battle_id, orders=0))
    about = {"battle_id": battle_id, "team": TEAM}
    update = library.answer("update", **about, known=0)
    scene = library.answer("scene", **about, known=update["known"])["scene"]
    first, second, *others = sorted(update["choices"], key=lambda each: each["unit"])
    danger = (
        tile
        for tile in scene["tiles"]
        if tile["at"] in first["throws"]
        and library.answer("preview", **about, unit=first["unit"], at=tile["at"])["buildings"]
    )
    begin = [{"begin": {"load": load(battle_id, orders=0)}}, {"key": "G"}, {"key": "Tab"}]
    back = [{"key": "Tab"}] * (len(others) + 1)
    tile = next(danger)
    x, y, z = middle_of(tile["at"], tile["height"] + tile["rise"] / 2)
    # This way, the button that ends the turn is in front of the tile.
    behind = next(
        View((x + ahead, y + beside, z), 0, 85, 1500)
        for ahead, beside in product(range(0, 1000, 10), range(0, 1500, 10))
        if dist(
            View((x + ahead, y + beside, z), 0, 85, 1500).on_screen((x, y, z), (1280, 720))
            or (0, 0),
            IN_THE_FIRST_BUTTON,
        )
        < 10  # noqa: PLR2004  Pixels
    )
    at_a_button = [{"key": "G"}, {"look": behind.as_step()}, {"aim": (x, y, z)}]
    steps = [*begin, *back, *at_a_button, *aim_at(tile, "click")]
    done = run_steps("nobody-asked", steps, WINDOW)
    try:
        check_state(done[2].state, second, scene)
        check_aim(done[-3].state, first, scene, None)
    except ScreenError as wrong:
        sys.exit(f"When the next soldier is chosen, or the mouse is on a button, {wrong}")
    [*_, clicked] = run_steps("button", [*begin[:1], *at_a_button, {"click": (x, y, z)}], WINDOW)
    if "button" not in clicked.click["on"]:
        sys.exit("The check did not aim at a button.")
    if not done[-1].click["order"] or done[-1].state["news"]:
        sys.exit("The game asks before a throw that is no danger to anybody of the team.")
    print("Without anybody of the team in a building, a grenade flies at once.")


def check_who_dies(before: Thing, warned: Thing, after: Thing) -> None:
    """Check that this battle is what we want to see: people in a building, on it, and beside it."""
    [building] = [each for each in warned["buildings"] if each["falls_after_turn_of"]]
    dead = {unit["id"]: unit["is_dead"] for unit in after["units"]}
    floors: dict[int, int] = {}
    for unit in warned["units"]:
        is_in = unit["at"] in building["tiles"]
        if is_in != dead[unit["id"]] or unit["is_dead"]:
            sys.exit(f"{unit['name']} should die exactly when the building collapses on them.")
        floors[unit["at"][2] if is_in else -1] = unit["id"]
    if floors.keys() != {-1, 0, 1} or any(
        e["name"] == building["name"] for e in after["buildings"]
    ):
        sys.exit("The building has to collapse with somebody inside, on its roof and beside it.")
    if len(after["obstacles"]) >= len(before["obstacles"]):
        sys.exit("The walls of the building are still there.")


def look_at_event(name: str, battle_id: str, number: int) -> Done:
    """Let the player look far away, and return where the camera goes when this event is shown."""
    steps = [
        {"begin": {"load": load(battle_id)}},
        {"show_at": number - 1},
        {"look": View((-20000, -20000, 0), 0, 40, 2000).as_step()},
        {"show_later": True},
        {"wait": SHORTER_THAN_AN_EVENT, "at_once": True},
        # What a step has done is written down when the next one begins.
        {"wait": 0, "at_once": True},
    ]
    return run_steps(name, steps, WINDOW)[-2]


def check_where_it_collapsed(library: Outside, battle_id: str) -> None:
    """Check that the camera shows where a building was, although nothing of it is left then."""
    library.answer("load", **load(battle_id))
    about = {"battle_id": battle_id, "team": TEAM}
    known = library.answer("update", **about, known=0)["known"]
    changes = library.answer("changes", **about, known=0)["changes"]
    types = [change["event"]["type"] for change in changes]
    number = known - len(changes) + 1 + types.index("building_collapsed")
    scene = library.answer("scene", **about, known=number - 1)["scene"]
    [building] = [each for each in scene["buildings"] if each["falls_after_turn_of"]]
    done = look_at_event("collapse-seen", battle_id, number)
    for at in building["tiles"]:
        if not (done.goal and done.goal.on_screen(middle_of(at, 0), (1280, 720))):
            sys.exit(f"When the building collapses, the camera goes to {done.goal}.")
    print("When a building collapses, the camera shows where it was.")


def check_a_shot_from_the_dark(library: Outside, battles: list[str]) -> None:
    """Check that the camera shows who is shot at, and from where as far as the team knows."""
    tried = 0
    for battle_id in battles:
        library.answer("load", **load(battle_id))
        about = {"battle_id": battle_id, "team": TEAM}
        known = library.answer("update", **about, known=0)["known"]
        changes = library.answer("changes", **about, known=0)["changes"]
        for number, change in enumerate(changes, known - len(changes) + 1):
            event = change["event"]
            scene = library.answer("scene", **about, known=number)["scene"]
            units = {unit["id"]: unit for unit in scene["units"]}
            if event["type"] != "shot_fired" or event["unit"] in units:
                continue
            done = look_at_event(f"dark-{tried}", battle_id, number)
            tried += 1
            if len(change["where"]) != 2:  # noqa: PLR2004  From where, and at whom
                sys.exit(f"A shot from the dark happens at {change['where']}.")
            expect_to_see(change["where"], scene, done, (1280, 720))
            break
        if tried == ENOUGH_FROM_THE_DARK:
            break
    if not tried:
        sys.exit("Nobody shoots from the dark in any battle.")
    print(f"After {tried} shots from the dark, the camera shows from where, and at whom.")


def check_who_is_chosen(library: Outside, battles: list[str]) -> None:
    """Choose one soldier after the other with the key, and check that the camera shows each."""
    seen: Counter[str] = Counter()
    steps: list[Thing] = []
    shown: list[tuple[int, Thing, Thing]] = []
    begun: list[int] = []
    for battle_id in battles:
        orders = library.answer("check", battle_id=battle_id)["orders"]
        for played in range(0, orders + 1, max(1, orders // MOMENTS_TO_CHOOSE)):
            library.answer("load", **load(battle_id, orders=played))
            about = {"battle_id": battle_id, "team": TEAM}
            update = library.answer("update", **about, known=0)
            scene = library.answer("scene", **about, known=update["known"])["scene"]
            mine = [u for u in scene["units"] if u["team"] == TEAM and not u["is_dead"]]
            if not update["choices"]:
                continue
            steps.append({"begin": {"load": load(battle_id, orders=played)}})
            roofs = {tuple(t["at"][:2]) for t in scene["tiles"] if t["at"][2]}
            # The first one is chosen from the start.
            begun.append(len(steps) - 1)
            for unit in [*mine[1:], mine[0]]:
                steps.append({"key": "Tab"})
                shown.append((len(steps) - 1, unit, scene))
                is_inside = not unit["at"][2] and tuple(unit["at"][:2]) in roofs
                seen["upstairs" if unit["at"][2] else "inside" if is_inside else "outside"] += 1
    done = run_steps("chosen", steps, WINDOW)
    for number in begun:
        expect_to_begin_well(done[number])
    for number, unit, scene in shown:
        expect_to_see([unit["at"]], scene, done[number], (1280, 720))
    if not seen["upstairs"] or not seen["inside"]:
        sys.exit(f"Nobody is chosen upstairs or inside: {seen}")
    where = ", ".join(f"{number} {what}" for what, number in seen.items())
    print(f"The camera shows everybody who is chosen: {where}.")
    print(f"To find a view took {done[-1].longest_search:.1f} ms at most.")


def find_in_a_scene(
    library: Outside, battles: list[str], what: str, is_wanted: Callable[[Thing], object]
) -> tuple[str, Thing]:
    """Return a battle that has a certain thing in its last scene, and the thing."""
    for battle_id in battles:
        library.answer("load", **load(battle_id))
        about = {"battle_id": battle_id, "team": TEAM}
        known = library.answer("update", **about, known=0)["known"]
        for thing in library.answer("scene", **about, known=known)["scene"][what]:
            if is_wanted(thing):
                return battle_id, thing
    sys.exit(f"In none of the {what} at the end of a battle is what this looks for.")


def check_clicks_through(library: Outside, battles: list[str]) -> None:
    """Click all over a ladder, a marker and a bar for cover, and check that nothing hits them."""
    in_ladder, ladder = find_in_a_scene(
        library, battles, "links", lambda link: link["kind"] == "ladder"
    )
    ends = [middle_of(ladder[end]["at"], ladder[end]["height"]) for end in ("a", "b")]
    middle = [sum(each) / 2 for each in zip(*ends, strict=True)]
    in_marker, marker = find_in_a_scene(library, battles, "markers", lambda _: True)
    # A marker is as high as somebody who stands there.
    x, y, z = middle_of(marker["at"], marker["height"])
    in_cover, unit = find_in_a_scene(
        library, battles, "units", lambda unit: not unit["is_dead"] and any(unit["cover"])
    )
    side, percent = next((side, percent) for side, percent in enumerate(unit["cover"]) if percent)
    bar = [
        at + part * TO_COVER
        for at, part in zip(middle_of(unit["at"], unit["height"]), (*SIDES[side], 0), strict=True)
    ]
    places = [
        ("links", in_ladder, middle),
        ("markers", in_marker, [x, y, z + BELLY]),
        ("cover", in_cover, [bar[0], bar[1], bar[2] + percent * COVER_HEIGHT / 2]),
    ]
    for name, battle_id, (x, y, z) in places:
        steps: list[Thing] = [{"begin": {"load": load(battle_id)}}]
        for yaw in (0, 90, 180, 270):
            steps.append({"look": View((x, y, z), yaw, 20, 600).as_step()})
            # The rungs of a ladder are 40 centimeters apart, and it is 70 wide.
            for beside in range(-40, 41, 8):
                at = (x + beside, y, z + beside) if yaw % 180 else (x, y + beside, z + beside)
                steps.append({"click": at})
        done = run_steps(f"through-{name}", steps, WINDOW)
        # In a click, a thing has the name of its list without the last letter.
        if any(f'"{name[:-1]}"' in json.dumps(each.click) for each in done):
            sys.exit(f"A click hits something of the {name}, and not what is behind it.")
    print("A click goes through a ladder, through a marker, and through a bar that shows cover.")


def check_new_battle(library: Outside, battle_id: str) -> None:
    """Leave a battle for a new one with its key, and then load one that does not exist."""
    unknown = {"load": load("00000000-0000-4000-8000-000000000000")}
    before = set((FOLDER / "saves").iterdir())
    steps = [
        {"begin": {"load": load(battle_id, orders=0)}},
        {"order": {"type": "shoot", "unit": 3, "target": 8}},
        # So near that the next battle has to begin from farther away
        {"look": View((0, 0, 0), 90, 80, 600).as_step()},
        {"key": "N"},
        {"begin": unknown},
    ]
    _, old, _, new, failed = run_steps("new", steps, WINDOW)
    folders = set((FOLDER / "saves").iterdir()) - before
    if len(folders) != 1 or not new.screens or not new.screens[-1]["pieces"]:
        sys.exit("The key N does not begin a new battle.")
    expect_to_begin_well(new)
    if "J" not in old.state["buttons"] or "J" in new.state["buttons"]:
        sys.exit("In a new battle, the camera can still go to what happened in the last one.")
    expect_no_seed(folders.pop() / "save.jsonl", FOLDER)
    problem = json.loads(library.ask(json.dumps(unknown)))["problem"]
    if failed.line != problem["message"]:
        sys.exit(f"Of the problem {problem}, the player reads {failed.line!r}.")
    print("A new battle begins with its key, and the seed is only in its save.")


def check_the_start(library: Outside, battle_id: str, over: str, old: str) -> None:
    """Start the game after a battle that goes on, after one that is over, and after an old save."""
    end = {"key": "Enter"}
    begin = {"begin": {"load": load(battle_id, orders=0)}}
    _, before = run_steps("before", [begin, end], WINDOW)
    # As a new program, so that no battle is open.
    [goes_on] = run_steps("start", [{"start": True}], WINDOW)
    shown = goes_on.screens and goes_on.screens[-1]["shown"]
    if shown != before.screens[-1]["shown"] or goes_on.line:
        sys.exit("The game does not start with the battle that the player has not finished.")
    expect_to_begin_well(goes_on)
    library.answer("load", **load(over))
    if not library.answer("update", battle_id=over, team=TEAM, known=0)["is_over"]:
        sys.exit(f"The battle {over} is not over.")
    make_newest(over, LONG_FROM_NOW)
    for name in ("after-the-end", "after-an-old-one"):
        saves = set((FOLDER / "saves").iterdir())
        [new] = run_steps(name, [{"start": True}], WINDOW)
        if len(set((FOLDER / "saves").iterdir()) - saves) != 1 or new.state["news"]:
            sys.exit(f"The game does not start with a new battle {name.replace('-', ' ')}.")
        expect_to_begin_well(new)
        make_newest(old, LONG_FROM_NOW + 1, version=1)
    empty, broken = FOLDER / "no-saves", FOLDER / "only-an-old-one"
    empty.mkdir()
    shutil.copytree(FOLDER / "saves" / old, broken / old)
    says = {empty: "", broken: "There is no save that can be loaded."}
    for folder, line in says.items():
        [begun] = run_steps(f"start-{folder.name}", [{"start": True}], WINDOW, folder)
        if not begun.screens or begun.line != line or begun.state["news"]:
            sys.exit(f"With {folder.name}, the game starts with {begun.line!r}.")
        expect_to_begin_well(begun)
    print("The game starts with the last battle, or with a new one when there is none.")


def check_without_soldiers(library: Outside, battle_id: str) -> None:
    """Click in a battle in which nobody of the player's team lives, so nobody can be chosen."""
    library.answer("load", **load(battle_id))
    about = {"battle_id": battle_id, "team": TEAM}
    known = library.answer("update", **about, known=0)["known"]
    scene = library.answer("scene", **about, known=known)["scene"]
    if any(unit["team"] == TEAM and not unit["is_dead"] for unit in scene["units"]):
        sys.exit("Somebody lives in the battle in which nobody should.")
    tile = scene["tiles"][0]
    x, y, z = middle_of(tile["at"], tile["height"] + tile["rise"] / 2)
    steps = [
        {"begin": {"load": load(battle_id)}},
        {"look": View((x, y, z), 0, 85, 600).as_step()},
        {"click": (x, y, z)},
    ]
    before, _, clicked = run_steps("nobody", steps, WINDOW)
    if clicked.click != {"on": {"tile": tile["at"]}, "order": None} or clicked.line != before.line:
        sys.exit(f"Without soldiers, a click does {clicked.click} and says {clicked.line!r}.")
    print("When nobody can be chosen, a click does nothing.")


def check_answers_without_json() -> None:
    """Let another library answer with something that is no JSON, and with two notices at once."""
    folder = FOLDER / "no-json"
    folder.mkdir()
    library = folder / "no_json.dll"
    how = ["-D", "warnings", "-g", "--edition", "2024", "--crate-type", "cdylib", "-o", library]
    command = ["rustc", *how, UNREAL / "no_json.rs"]
    # In the folder of the sim engine, so that this is the same version of Rust.
    subprocess.run(command, cwd=ENGINE, check=True)  # noqa: S603  As in programs.py
    steps: list[Thing] = [{"key": "N"}, {"key": "Enter"}]
    for step in run_steps("without-json", steps, f'{WINDOW} -Adapter="{library}"'):
        if step.screens or not step.line.startswith("The game hit a mistake"):
            sys.exit(f"Of an answer that is no JSON, the player reads {step.line!r}.")
    begin = {"begin": {"load": load("00000000-0000-4000-8000-000000000000")}}
    [told] = run_steps("two-notices", [begin], f'{WINDOW} -Adapter="{library}"')
    if told.state["news"] != "One. Two.":
        sys.exit(f"Of two notices at once, the player reads {told.state['news']!r}.")
    print("When an answer is no JSON, the player is told, and the game goes on.")


def say_how_long(steps: list[Thing], done: list[Done]) -> None:
    """Print the longest pauses that a player would feel."""
    longest: dict[str, float] = defaultdict(float)
    for step, wrote in zip(steps, done, strict=True):
        what = str(step.get("key") or step.get("button") or next(iter(step)))
        longest[what] = max(longest[what], wrote.longest_frame or 0)
    names = {
        "begin": "when a battle begins",
        "click": "after a click",
        "Enter": "for the turn of the bots",
        "SpaceBar": "to skip what they did",
    }
    # That it is fast enough is checked with the longest battles.
    said = ", ".join(f"{longest[what]:.0f} ms {name}" for what, name in names.items())
    print(f"The longest pauses: {said}.")


def check_the_longest_battles() -> None:
    ids = write_longest_battles(FOLDER / "saves")
    steps: list[Thing] = [{"begin": {"load": load(each)}} for each in ids * TRIES]
    times = [step.longest_frame or 0 for step in run_steps("longest", steps, WINDOW)]
    slowest = max(min(times[at :: len(ids)]) for at in range(len(ids)))
    print(f"To load and draw the longest battle there is takes {slowest:.0f} ms.")
    if slowest >= LOAD_LIMIT_MS:
        sys.exit(f"That is too slow. It MUST be less than {LOAD_LIMIT_MS} ms.")


def check() -> None:
    # Only what earlier runs of this have left there
    shutil.rmtree(FOLDER, ignore_errors=True)
    names, orders = write_saves(FOLDER / "saves")
    # Whoever plays changes the saves. The program outside plays the same battles before the game.
    shutil.copytree(FOLDER / "saves", FOLDER / "outside")
    library = Outside(FOLDER / "outside")
    colors: Colors = defaultdict(set)
    saved = [battle_id for name, battle_id in names.items() if not name.startswith("seed")]
    check_saved_battles(library, saved, colors)
    played = [names[name] for name in names if name.startswith(PLAYED)]
    check_clicks(library, played, colors)
    large, small = ([names[each] for each in names if each.startswith(kind)] for kind in PLAYED)
    check_pictures(library, large, small)
    check_camera(names["seed-9"])
    check_what_the_camera_shows(library, names["to-follow"], orders)
    check_a_shot_from_the_dark(library, list(names.values()))
    check_who_is_chosen(library, [names["people-in-a-hut"], names["to-follow"], *played])
    check_the_floors(names["people-in-a-hut"])
    check_a_collapse(library, names["people-in-a-hut"])
    check_where_it_collapsed(library, names["people-in-a-hut"])
    check_nobody_is_asked(library, names["aliens-in-a-hut"])
    check_clicks_through(library, list(names.values()))
    check_new_battle(library, names["people-in-a-hut"])
    check_without_soldiers(library, names["both-teams-dead"])
    check_answers_without_json()
    check_after_a_panic(names["seed-9"])
    check_what_does_not_work(library, names["seed-9"], names["seed-24"])
    check_the_start(library, names["seed-9"], names["both-teams-dead"], names["seed-24"])
    check_the_longest_battles()
    try:
        check_colors(colors)
    except ScreenError as wrong:
        sys.exit(f"The colors are wrong: {wrong}")
    library.close()


if __name__ == "__main__":
    check()
