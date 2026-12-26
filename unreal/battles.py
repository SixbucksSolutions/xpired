"""Check that battles in the finished game go as they do outside of it.

build.py asks this after every build. The game gets a file with requests for the SimMediator, and
writes down every answer (RequestSender.h). Nothing is drawn, so this takes a few seconds.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, NamedTuple

from outside import Outside
from programs import ENGINE, GAME, SAVED, build_library, play

FOLDER = SAVED / "battles"
LONGEST_BATTLES = ENGINE.parent / "tests/longest_battles.py"
SAVES_TO_SHOW = ENGINE.parent / "tests/saves_to_show.py"
# Text goes to Rust and back in another encoding than Unreal has, so this is not only in English.
NOT_ENGLISH = "Kämpfe 戦い 🎲"
SAVES = NOT_ENGLISH
FINISHED = ENGINE / "target/release/xpired_adapter.dll"
# With the request that panics on purpose. It MUST NOT get into a game.
FOR_TESTS = ENGINE / "target/debug/xpired_adapter.dll"
# As in Adapter.cpp.
WITHOUT_LIBRARY = 4
# For the longest battle there is, as in tests/test_rust_saves.py.
LOAD_LIMIT_MS = 500

PLAYERS = {"soldiers": "person", "aliens": "hunter_bot"}
START = {"start_random": {"players": PLAYERS}}
PANIC: dict[str, Any] = {"panic_for_tests": {}}
# She does not know this one, and says so with its name in the answer.
UNKNOWN: dict[str, Any] = {NOT_ENGLISH: {}}


def load(battle_id: str = "BATTLE_ID", **more: int) -> dict[str, Any]:
    return {"load": {"battle_id": battle_id, "players": PLAYERS, **more}}


def about_battle(what: str, **more: object) -> dict[str, Any]:
    return {what: {"battle_id": "BATTLE_ID", "team": "soldiers", **more}}


UPDATE = about_battle("update", known=0)
OVERWATCH = about_battle("order", order={"type": "overwatch", "unit": 1})
# After this one, the bots play their whole turn.
END_TURN = about_battle("order", order={"type": "end_turn"})


class Played(NamedTuple):
    exit_code: int
    answers: list[str]
    log: str


def line(request: dict[str, Any]) -> str:
    return json.dumps(request, ensure_ascii=False) + "\n"


def write_saves(folder: Path) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Return the ID of each battle by its name, and the orders for the one named `to-follow`."""
    command = [sys.executable, SAVES_TO_SHOW, folder]
    made = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")  # noqa: S603  Our own
    answer = json.loads(made.stdout)
    return answer["ids"], answer["orders"]


def play_inside(name: str, requests: list[dict[str, Any]], library: Path | None = None) -> Played:
    """Start the finished game, and let it send some requests."""
    folder = FOLDER / name
    (folder / SAVES).mkdir(parents=True, exist_ok=True)
    asked, answered, log = folder / "requests.jsonl", folder / "answers.jsonl", folder / "game.log"
    asked.write_text("".join(map(line, requests)), encoding="utf-8")
    options = f'-Requests="{asked}" -Answers="{answered}" -Saves="{folder / SAVES}" -nullrhi'
    if library:
        options += f' -Adapter="{library}"'
    code = play(options, log)
    # Only a line feed ends an answer. `splitlines` would also stop at rarer signs inside of one.
    answers = answered.read_text(encoding="utf-8").split("\n")[:-1] if answered.exists() else []
    return Played(code, answers, log.read_text(encoding="utf-8"))


def play_outside(saves: Path, battle_id: str, requests: list[dict[str, Any]]) -> list[str]:
    """Send some requests to the same library from Python, without the game."""
    library = Outside(saves)
    answers = [library.ask(line(each).replace("BATTLE_ID", battle_id)) for each in requests]
    library.close()
    return answers


def difference(inside: list[str], outside: list[str]) -> str | None:
    """Return where two lists of answers differ first, or None when they are the same."""
    if len(inside) != len(outside):
        return f"{len(inside)} answers in the game, and {len(outside)} outside."
    for number, (one, other) in enumerate(zip(inside, outside, strict=True), start=1):
        if one != other:
            # In case one of them ends where the other one goes on
            pairs = zip(f"{one}\n", f"{other}\n", strict=False)
            same = next(at for at, (here, there) in enumerate(pairs) if here != there)
            around = slice(max(0, same - 40), same + 40)
            return (
                f"Answer {number}, letter {same + 1}: {one[around]!r} in the game, and"
                f" {other[around]!r} outside."
            )
    return None


def files_with(text: str, folder: Path) -> list[Path]:
    """Find every file that has a text in it, in one of the two encodings that Unreal writes."""
    wanted = [text.encode("utf-8"), text.encode("utf-16-le")]
    files = [file for file in sorted(folder.rglob("*")) if file.is_file()]
    return [file for file in files if any(each in file.read_bytes() for each in wanted)]


def expect_no_seed(save: Path, folder: Path) -> None:
    """Fail when the seed of a battle is where a player could find it."""
    setup = json.loads(save.read_text(encoding="utf-8").split("\n")[2])
    seed = setup["battle_setup"]["seed"]
    # The game's own folder has what Unreal writes without being asked.
    found = files_with(seed, folder) + files_with(seed, GAME.parents[2] / "Saved")
    if save not in found:
        sys.exit("The search for the seed does not even find it in the save, where it has to be.")
    if elsewhere := [file for file in found if file.name not in {"save.jsonl", "log.jsonl"}]:
        sys.exit(f"The seed is where a player could find it: {elsewhere}")


def milliseconds(log: str) -> list[tuple[float, float]]:
    """Return how long each request took, and how long it took to read its answer."""
    times = re.findall(r"LogAdapter: ([\d.]+) ms, and ([\d.]+) ms to read", log)
    return [(float(asked), float(read)) for asked, read in times]


def kind(answer: str) -> str | None:
    """Return the kind of a problem, or None for an answer without one."""
    problem = json.loads(answer).get("problem")
    return problem and problem["kind"]


def check_the_same_battle() -> None:
    requests = [START, UPDATE, OVERWATCH, END_TURN, UPDATE, UNKNOWN, PANIC]
    inside = play_inside("same", requests)
    kinds = [None, None, None, None, None, "mistake", "mistake"]
    if inside.exit_code or [kind(each) for each in inside.answers] != kinds:
        sys.exit(f"The battle in the game did not work. See {FOLDER / 'same'}.")
    # The game has closed the battle. A copy, so that what the game has saved stays as it was.
    saves = FOLDER / "outside" / SAVES
    shutil.copytree(FOLDER / "same" / SAVES, saves)
    save = next((FOLDER / "same").rglob("save.jsonl"))
    outside = play_outside(saves, save.parent.name, [load(orders=0), *requests[1:]])
    if wrong := difference(inside.answers, outside):
        sys.exit(f"The same battle went another way outside of the game. {wrong}")
    letters = sum(map(len, outside))
    print(f"A battle in the game went as it does outside, in {letters:,} letters.")

    expect_no_seed(save, FOLDER)


def write_longest_battles(folder: Path) -> list[str]:
    """Write a save of the longest battles that the rules allow, and return their IDs."""
    command = [sys.executable, LONGEST_BATTLES, folder]
    made = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")  # noqa: S603  Our own
    return made.stdout.split()


def check_the_longest_battles() -> None:
    folder = FOLDER / "longest" / SAVES
    folder.mkdir(parents=True)
    ids = write_longest_battles(folder)
    requests = [request for each in ids for request in (load(each), UPDATE)]
    played = play_inside("longest", requests)
    if played.exit_code or any(map(kind, played.answers)) or len(played.answers) != len(requests):
        sys.exit(f"The game did not load the longest battles. See {FOLDER / 'longest'}.")
    times = milliseconds(played.log)
    for (loaded, _), (asked, read) in zip(times[::2], times[1::2], strict=True):
        print(
            f"A longest battle: {loaded:.0f} ms to load, {asked:.1f} ms for the first update, and"
            f" {read:.1f} ms to read its JSON."
        )
        if loaded + asked + read >= LOAD_LIMIT_MS:
            sys.exit(f"That is too slow. It MUST be less than {LOAD_LIMIT_MS} ms.")


def check_a_panic() -> None:
    build_library("--features", "panics-for-tests")
    requests = [START, OVERWATCH, UPDATE, PANIC, UPDATE, load(), UPDATE, END_TURN]
    played = play_inside("panic", requests, FOR_TESTS)
    kinds = [None, None, None, "crash", "not_open", None, None, None]
    if played.exit_code or [kind(each) for each in played.answers] != kinds:
        sys.exit(f"The game did not go on well after a panic. See {FOLDER / 'panic'}.")
    if played.answers[2] != played.answers[6]:
        sys.exit("After a panic, the save has another battle than before.")
    # Unreal and Rust both look for the lines with DbgHelp, a part of Windows.
    for part in ["This is on purpose.", "requests.rs:", "xpired_ask"]:
        if part not in played.log:
            sys.exit(f"The game's log of a panic has no {part!r}. See {FOLDER / 'panic'}.")
    if GAME.with_name(FINISHED.name).read_bytes() != FINISHED.read_bytes():
        sys.exit("The finished game has another library than the one from cargo build --release.")
    print("After a panic, the game went on from the last save.")


def check_missing_files() -> None:
    for left_out in [".dll", ".pdb"]:
        folder = FOLDER / f"without{left_out}"
        folder.mkdir(parents=True)
        for file in [FINISHED, FINISHED.with_suffix(".pdb")]:
            if file.suffix != left_out:
                shutil.copy(file, folder)
        played = play_inside(folder.name, [START], folder / FINISHED.name)
        said = f"A file of the game is missing: {folder.as_posix()}/xpired_adapter{left_out}"
        if played.exit_code != WITHOUT_LIBRARY or said not in played.log or played.answers:
            sys.exit(f"The game did not say that its {left_out} is missing. See {folder}.")
    print("Without a file of the library, the game says so and ends.")


def check() -> None:
    # Only what earlier runs of this have left there.
    shutil.rmtree(FOLDER, ignore_errors=True)
    check_the_same_battle()
    check_the_longest_battles()
    check_a_panic()
    check_missing_files()


if __name__ == "__main__":
    check()
