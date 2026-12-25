"""Check that the finished game shows what there is to show, and that a click hits what it seems to.

build.py asks this after every build, because no other test sees what Unreal shows. The game gets a
file with steps, and after each event it writes down everything that stands on its screen
(BattleChecker.h). A program outside asks the same library for the scene at that moment, and
compare.py compares the two.
"""

import json
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import Any

from battles import expect_no_seed
from compare import TEAM, Colors, ScreenError, Thing, check_colors, compare, expect
from outside import Outside
from pictures import check_picture, find_moments, steps_for
from player import Player
from programs import ENGINE, SAVED, play

FOLDER = SAVED / "screen"
SAVES_TO_SHOW = ENGINE.parent / "tests/saves_to_show.py"
PLAYERS = {"soldiers": "person", "aliens": "hunter_bot"}
# Somebody plays these with clicks from the beginning until they are over. The rough ones are small,
# and full of stairs, ladders, doors and slopes.
# The others are of the usual size.
PLAYED = ("seed", "rough")
WINDOW = "-windowed -ResX=1280 -ResY=720"
# How long a player may wait for the beginning of a battle, as in tests/test_games.py
LIMIT_MS = 500


@dataclass
class Done:
    """What the game wrote for one step."""

    screens: list[Thing] = field(default_factory=list[Thing])
    click: Thing = field(default_factory=dict[str, Any])
    # In milliseconds. This is what somebody feels who plays.
    longest_frame: float | None = None
    # The newest line that the player can read
    line: str = ""


def write_saves(folder: Path) -> dict[str, str]:
    command = [sys.executable, SAVES_TO_SHOW, folder]
    made = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")  # noqa: S603  Our own
    return json.loads(made.stdout)


def load(battle_id: str, **more: int) -> Thing:
    return {"battle_id": battle_id, "players": PLAYERS, **more}


def run_steps(name: str, steps: list[Thing], options: str) -> list[Done]:
    """Let the game do the steps, and return what it wrote for each."""
    folder = FOLDER / name
    folder.mkdir()
    asked, report, log = folder / "steps.jsonl", folder / "report.jsonl", folder / "game.log"
    asked.write_text("".join(json.dumps(step) + "\n" for step in steps), encoding="utf-8")
    files = f'-Steps="{asked}" -Report="{report}" -Saves="{FOLDER / "saves"}"'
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
            step.longest_frame = each.get("after", {}).get("longest_frame_ms", step.longest_frame)
            step.line = each.get("after", {}).get("line", step.line)
    if code or any(step.longest_frame is None for step in done):
        sys.exit(f"The game ended with {code} before the last step. {log} says why.")
    return done


def check_battle(library: Outside, battle_id: str, screens: list[Thing], colors: Colors) -> None:
    """Compare every screen of a battle with the scene outside. The battle has to be open."""
    about = {"battle_id": battle_id, "team": TEAM}
    changes = library.answer("changes", **about, known=0)["changes"]
    for screen in screens:
        shown = screen["shown"]
        now = library.answer("scene", **about, known=shown)
        try:
            compare(screen, now["scene"], colors)
            turn = now["turn"] and f"Turn {now['turn']['number']} of the {now['turn']['team']}"
            expect(screen["turn"] == (turn or ""), f"it says {screen['turn']!r}, and not {turn!r}")
            text = changes[shown - 1]["text"]
            # The battle was opened there, and nobody has to be told what was before.
            is_told = shown == screens[0]["shown"] or text is None or screen["line"] == text
            expect(is_told, f"it says {screen['line']!r}, and not {text!r}")
        except ScreenError as wrong:
            sys.exit(
                f"After {shown} events of the battle {battle_id}, the screen is wrong: {wrong}"
            )


def check_saved_battles(library: Outside, battles: list[str], colors: Colors) -> None:
    """Show each saved battle event by event."""
    steps: list[Thing] = []
    for battle_id in battles:
        steps += [{"begin": {"load": load(battle_id)}}, {"show_at": 1}, {"show_later": True}]
    done = run_steps("saved", steps, "-nullrhi")
    events = 0
    for first, battle_id in zip(count(0, 3), battles, strict=False):
        library.answer("load", **load(battle_id))
        known = library.answer("update", battle_id=battle_id, team=TEAM, known=0)["known"]
        screens = done[first + 1].screens + done[first + 2].screens
        if [screen["shown"] for screen in screens] != list(range(1, known + 1)):
            sys.exit(f"The game did not show every event of the battle {battle_id}.")
        check_battle(library, battle_id, screens, colors)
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
    # Without graphics, Unreal has no window that a click could go through.
    done = run_steps("clicks", steps, WINDOW)
    hits: Counter[str] = Counter()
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
        library.answer("load", **load(player.battle_id))
        check_battle(library, player.battle_id, screens, colors)
        events += len(screens)
    print("Clicks: " + ", ".join(f"{number} on {what}" for what, number in hits.most_common()))
    print(f"Each hit the right thing, and the screen was right after each of {events} events.")
    say_how_long(steps, done)


def check_pictures(library: Outside, battles: list[str]) -> None:
    """Take pictures in the battles that the game has just played."""
    try:
        moments = list(find_moments(library, [load(each) for each in battles]))
        files = [FOLDER / f"{moment.name}.png" for moment in moments]
        steps: list[Thing] = []
        for moment, file in zip(moments, files, strict=True):
            steps += steps_for(moment, {"load": load(moment.battle_id)}, file)
        run_steps("pictures", steps, WINDOW)
        units = sum(map(check_picture, files, moments, strict=True))
    except ScreenError as wrong:
        sys.exit(f"The pictures are wrong: {wrong}")
    print(f"In {len(files)} pictures, {units} units have their color, and nothing else looks so.")
    print(f"Look at them in {FOLDER}.")


def check_new_battle(library: Outside) -> None:
    """Begin a new battle with its key, and then load one that does not exist."""
    unknown = {"load": load("00000000-0000-4000-8000-000000000000")}
    before = set((FOLDER / "saves").iterdir())
    new, failed = run_steps("new", [{"key": "N"}, {"begin": unknown}], WINDOW)
    [folder] = set((FOLDER / "saves").iterdir()) - before
    if not new.screens or not new.screens[-1]["pieces"]:
        sys.exit("The key N does not begin a new battle.")
    expect_no_seed(folder / "save.jsonl", FOLDER)
    problem = json.loads(library.ask(json.dumps(unknown)))["problem"]
    if failed.line != problem["message"]:
        sys.exit(f"Of the problem {problem}, the player reads {failed.line!r}.")
    print("A new battle begins with its key, and the seed is only in its save.")


def say_how_long(steps: list[Thing], done: list[Done]) -> None:
    """Print the longest pauses that a player would feel."""
    longest: dict[str, float] = defaultdict(float)
    for step, wrote in zip(steps, done, strict=True):
        what = str(step.get("key") or next(iter(step)))
        longest[what] = max(longest[what], wrote.longest_frame or 0)
    names = {
        "begin": "when a battle begins",
        "click": "after a click",
        "Enter": "for the turn of the bots",
        "SpaceBar": "to skip what they did",
    }
    said = ", ".join(f"{longest[what]:.0f} ms {name}" for what, name in names.items())
    print(f"The longest pauses: {said}.")
    if longest["begin"] >= LIMIT_MS:
        sys.exit(f"That is too slow. To begin a battle MUST take less than {LIMIT_MS} ms.")


def check() -> None:
    # Only what earlier runs of this have left there
    shutil.rmtree(FOLDER, ignore_errors=True)
    names = write_saves(FOLDER / "saves")
    # Whoever plays changes the saves. The program outside plays the same battles before the game.
    shutil.copytree(FOLDER / "saves", FOLDER / "outside")
    library = Outside(FOLDER / "outside")
    colors: Colors = defaultdict(set)
    saved = [battle_id for name, battle_id in names.items() if not name.startswith("seed")]
    check_saved_battles(library, saved, colors)
    played = [names[name] for name in names if name.startswith(PLAYED)]
    check_clicks(library, played, colors)
    check_pictures(library, [names[name] for name in names if name.startswith(PLAYED[0])])
    check_new_battle(library)
    try:
        check_colors(colors)
    except ScreenError as wrong:
        sys.exit(f"The colors are wrong: {wrong}")
    library.close()


if __name__ == "__main__":
    check()
