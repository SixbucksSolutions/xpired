"""What the server answers over HTTP. One test for each kind of request is enough."""

import http.client
import json
from collections.abc import Iterator
from pathlib import Path
from threading import Thread
from typing import Any

import pytest

from xpired.codec import from_lines
from xpired.dice import MAX_SEED
from xpired.events import BattleEnded
from xpired.server import make_server

JSON = {"Content-Type": "application/json"}


@pytest.fixture(scope="module")
def saves(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("saves")


@pytest.fixture(scope="module")
def port(saves: Path) -> Iterator[int]:
    """Start one server for all tests in this file, and return its port.

    Port 0 means that the system chooses a free one, so tests can run at the same time.
    """
    with make_server(0, saves) as running:
        Thread(target=running.serve_forever, daemon=True).start()
        yield running.server_port
        running.shutdown()


def request(
    port: int,
    method: str,
    path: str,
    body: str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    connection.request(method, path, body, headers or {})
    response = connection.getresponse()
    return response.status, response.read().decode()


def post(port: int, path: str, body: object) -> tuple[int, Any]:
    status, reply = request(port, "POST", path, json.dumps(body), JSON)
    return status, json.loads(reply)


def start_game(port: int, body: dict[str, Any]) -> dict[str, Any]:
    status, reply = post(port, "/api/games", body)
    assert status == 201, reply
    return reply


def give(port: int, game: int, order: dict[str, Any]) -> dict[str, Any]:
    status, reply = post(port, f"/api/games/{game}/orders", order)
    assert status == 200, reply
    return reply


def simple_order(update: dict[str, Any]) -> dict[str, Any]:
    """Stand still, shoot whatever comes into view and wait for the rest."""
    order: dict[str, Any] = {"type": "end_turn"}
    for unit in update["choices"]:
        if unit["shots"]:
            target = unit["shots"][0]["target"]
            order = {"type": "shoot", "unit": unit["unit"], "target": target}
        elif unit["reload"]:
            order = {"type": "reload", "unit": unit["unit"]}
        elif unit["overwatch"]:
            order = {"type": "overwatch", "unit": unit["unit"]}
    return order


def setup_of(saves: Path, game: int) -> dict[str, Any]:
    lines = (saves / f"{game}.jsonl").read_text(encoding="utf-8").split("\n")
    return json.loads(lines[0])


def test_fight_a_battle_and_fetch_its_recording(port: int) -> None:
    status, body = request(port, "POST", "/api/battles", '{"seed": "7"}', JSON)
    summary = json.loads(body)
    assert status == 201
    assert summary["seed"] == "7"
    assert summary in json.loads(request(port, "GET", "/api/battles")[1])
    status, recording = request(port, "GET", f"/api/battles/{summary['id']}/events")
    assert status == 200
    assert len(from_lines(recording)) == summary["events"]


def test_the_server_chooses_a_seed_when_nobody_gives_one(port: int, saves: Path) -> None:
    fights = [request(port, "POST", "/api/battles", "{}", JSON) for _ in range(2)]
    assert [status for status, _ in fights] == [201, 201]
    assert len({json.loads(body)["seed"] for _, body in fights}) == 2

    games = [start_game(port, {}) for _ in range(2)]
    assert len({setup_of(saves, game["game"])["seed"] for game in games}) == 2


def test_a_game_can_be_started_again(port: int, saves: Path) -> None:
    first = start_game(port, {"seed": "3141592653"})
    after = give(port, first["game"], simple_order(first))
    before = (saves / f"{first['game']}.jsonl").read_bytes()

    again = start_game(port, {"again": first["game"]})
    number = again["game"]
    assert number > first["game"]
    assert again == first | {"game": number}
    assert setup_of(saves, number) == setup_of(saves, first["game"])
    assert give(port, number, simple_order(first)) == after | {"game": number}
    assert (saves / f"{first['game']}.jsonl").read_bytes() == before


def test_a_game_that_cannot_be_loaded_cannot_be_started_again(port: int, saves: Path) -> None:
    game = start_game(port, {"seed": "1"})["game"]
    # The server has not opened this one, so it has to read the file.
    bad = game + 100
    save = (saves / f"{game}.jsonl").read_text(encoding="utf-8")
    (saves / f"{bad}.jsonl").write_text(save.replace('"max_turns":20', '"max_turns":-1'))
    for number, expected in ((bad, 409), (999_999, 404)):
        loaded = request(port, "GET", f"/api/games/{number}")
        started = request(port, "POST", "/api/games", json.dumps({"again": number}), JSON)
        assert started == loaded
        assert loaded[0] == expected
    (saves / f"{bad}.jsonl").unlink()


def test_what_makes_no_sense_is_refused_and_says_why(port: int) -> None:
    number = start_game(port, {"seed": "1"})["game"]
    game = f"/api/games/{number}"
    seed = "A seed is a whole number from 0 to 2^256 - 1, without anything but its digits."
    cases: tuple[tuple[str, object, int, str], ...] = (
        ("/api/games", [], 400, "Send {}"),
        ("/api/games", {"seed": 7}, 400, "Send {}"),
        ("/api/games", {"seed": "7", "map": 1}, 400, "Send {}"),
        ("/api/games", {"seed": "seven"}, 400, seed),
        ("/api/games", {"again": True}, 400, "Send {}"),
        ("/api/games", {"again": number, "seed": "7"}, 400, "Send {}"),
        ("/api/games", {"seed": "7" * 1_000}, 400, "at most"),
        ("/api/games", {"again": 999}, 404, "no such battle"),
        ("/api/battles", {"again": number}, 400, "Send {}"),
        (f"{game}/orders", {"type": "dance"}, 400, ""),
        (f"{game}/orders", {"type": "overwatch"}, 400, ""),
        (f"{game}/orders", {"type": "reload", "unit": 1}, 409, "already loaded"),
        (f"{game}/preview", {"type": "overwatch", "unit": 1}, 400, ""),
        (f"{game}/preview", {"type": "throw_grenade", "unit": 1, "at": [-1, 0, 0]}, 409, "tile"),
        ("/api/games/999/orders", {"type": "end_turn"}, 404, "no such battle"),
        ("/api/nothing", {}, 404, "nothing at this address"),
    )
    for path, body, status, why in cases:
        found, reply = post(port, path, body)
        assert found == status, (path, body)
        assert reply["error"], (path, body)
        assert why in reply["error"], (path, body)
    assert request(port, "POST", "/api/games", "seed", JSON)[0] == 400
    for path in ("/", "/api/battles/999/events", "/api/games/999", "/api/games/../x"):
        assert request(port, "GET", path)[0] == 404


def test_a_web_page_on_another_site_cannot_play(port: int) -> None:
    # A page on example.com can make that name lead to this computer, and then its scripts may talk
    # to the server. But the browser still sends the name, and that gives it away.
    assert request(port, "GET", "/api/battles", headers={"Host": "example.com"})[0] == 403
    # A form on any page can send this type without asking first. For JSON, the browser asks the
    # server whether it wants that, and ours never says yes.
    headers = {"Content-Type": "text/plain"}
    assert request(port, "POST", "/api/battles", '{"seed": "7"}', headers)[0] == 400


def shows(seed: int, text: str) -> bool:
    """Look for a seed in decimal digits, and in hexadecimal ones from both ends.

    The dice take the bytes of a seed with the lowest one first, so it could also get out in that
    order.
    """
    size = (seed.bit_length() + 7) // 8
    ends = (seed.to_bytes(size, "big").hex(), seed.to_bytes(size, "little").hex())
    return any(written in text.lower() for written in (str(seed), *ends))


def test_nobody_who_plays_is_told_the_seed_before_the_battle_is_over(
    port: int, saves: Path
) -> None:
    # It has all 256 bits, and its digits cannot be in an answer by accident.
    seed = MAX_SEED // 3 * 2 + 2**200 // 7
    told: list[str] = []
    statuses: set[int] = set()

    def ask(method: str, path: str, body: object = None) -> dict[str, Any]:
        sent = None if body is None else json.dumps(body)
        status, reply = request(port, method, path, sent, JSON)
        statuses.add(status)
        told.append(reply)
        return json.loads(reply)

    update = ask("POST", "/api/games", {"seed": str(seed)})
    assert [unit["side"] for unit in update["events"][0]["units"]] == ["soldiers"] * 4
    number = update["game"]
    game = f"/api/games/{number}"
    # The save has it, so it would be found if an answer had it too.
    assert shows(seed, (saves / f"{number}.jsonl").read_text(encoding="utf-8"))
    ask("POST", "/api/games", {"again": number})
    throws = 0
    while not update["over"]:
        assert ask("GET", game)["choices"] == update["choices"]
        ask("GET", "/api/games")
        for unit in update["choices"]:
            for at in unit["throws"][:1]:
                throw = {"type": "throw_grenade", "unit": unit["unit"], "at": at}
                assert ask("POST", f"{game}/preview", throw)["tiles"]
                throws += 1
        ask("POST", f"{game}/orders", {"type": "overwatch", "unit": 9})
        ask("POST", f"{game}/orders", {"type": "dance"})
        ask("POST", f"{game}/preview", {"type": "throw_grenade", "unit": 1, "at": [-1, 0, 0]})
        assert "events" not in ask("GET", f"{game}/events")
        update = ask("POST", f"{game}/orders", simple_order(update))
    ask("GET", game)
    saved = json.loads(request(port, "GET", "/api/games")[1])
    assert next(save for save in saved if save["game"] == number)["over"]
    ask("GET", "/api/games/999")
    assert throws > 0
    assert statuses == {200, 201, 400, 404, 409}
    assert not shows(seed, "\n".join(told))
    recording = request(port, "GET", f"{game}/events")[1]
    assert shows(seed, recording)
    assert isinstance(from_lines(recording)[-1], BattleEnded)
