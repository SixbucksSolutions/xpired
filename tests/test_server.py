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


def start_game(port: int, body: dict[str, Any]) -> dict[str, Any]:
    status, reply = request(port, "POST", "/api/games", json.dumps(body), JSON)
    assert status == 201, reply
    return json.loads(reply)


def give(port: int, game: int, order: dict[str, Any]) -> dict[str, Any]:
    status, reply = request(port, "POST", f"/api/games/{game}/orders", json.dumps(order), JSON)
    assert status == 200, reply
    return json.loads(reply)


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
    """Read how a game started from its save on the disk."""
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


@pytest.mark.parametrize("path", ["/api/battles", "/api/games"])
@pytest.mark.parametrize(
    "body",
    [
        "",
        "seed",
        "[]",
        "null",
        '{"seed": "-1"}',
        '{"seed": 7}',
        '{"seed": "7.5"}',
        '{"seed": 1.5}',
        '{"seed": true}',
        '{"seed": null}',
        '{"sede": 7}',
        '{"seed": "7", "map": 1}',
        '{"again": "1"}',
        '{"again": true}',
        '{"again": 1, "seed": 7}',
    ],
)
def test_bad_ways_to_start_are_refused(port: int, path: str, body: str) -> None:
    status, reply = request(port, "POST", path, body, JSON)
    assert status == 400
    assert json.loads(reply)["error"]


@pytest.mark.parametrize("path", ["/api/battles", "/api/games"])
@pytest.mark.parametrize("seed", ["", "seven", "-1", "07", "1.5", str(MAX_SEED + 1)])
def test_a_person_who_typed_a_bad_seed_is_told_what_a_seed_is(
    port: int, path: str, seed: str
) -> None:
    status, reply = request(port, "POST", path, json.dumps({"seed": seed}), JSON)
    assert status == 400
    expected = "A seed is a whole number from 0 to 2^256 - 1, without anything but its digits."
    assert json.loads(reply)["error"] == expected


def test_the_last_seed_starts_a_battle(port: int, saves: Path) -> None:
    game = start_game(port, {"seed": str(MAX_SEED)})["game"]
    assert setup_of(saves, game)["seed"] == str(MAX_SEED)


def test_only_a_game_can_be_started_again(port: int) -> None:
    status, reply = request(port, "POST", "/api/battles", '{"again": 1}', JSON)
    assert status == 400
    assert "again" not in json.loads(reply)["error"]


def test_the_server_chooses_a_seed_when_nobody_gives_one(port: int, saves: Path) -> None:
    fights = [request(port, "POST", "/api/battles", "{}", JSON) for _ in range(2)]
    assert [status for status, _ in fights] == [201, 201]
    assert len({json.loads(body)["seed"] for _, body in fights}) == 2

    games = [start_game(port, {}) for _ in range(2)]
    assert len({setup_of(saves, game["game"])["seed"] for game in games}) == 2


def test_a_game_can_be_started_again(port: int, saves: Path) -> None:
    first = start_game(port, {"seed": "3141592653"})
    orders: list[dict[str, Any]] = []
    updates = [first]
    while not updates[-1]["over"]:
        orders.append(simple_order(updates[-1]))
        updates.append(give(port, first["game"], orders[-1]))
    save = saves / f"{first['game']}.jsonl"
    before = save.read_bytes()

    again = start_game(port, {"again": first["game"]})
    number = again["game"]
    assert number > first["game"]
    assert setup_of(saves, number) == setup_of(saves, first["game"])
    for order, update in zip([None, *orders], updates, strict=True):
        found = again if order is None else give(port, number, order)
        assert found == update | {"game": number}
    assert save.read_bytes() == before
    assert (saves / f"{number}.jsonl").read_bytes() == before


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


def test_the_list_of_games_does_not_tell_the_seed(port: int) -> None:
    start_game(port, {"seed": "7"})
    games = json.loads(request(port, "GET", "/api/games")[1])
    assert games
    assert not any("seed" in game for game in games)


@pytest.mark.parametrize("path", ["/", "/api/battles/999/events", "/api/battles/x/events"])
def test_unknown_addresses_are_not_found(port: int, path: str) -> None:
    assert request(port, "GET", path)[0] == 404


def test_other_host_names_are_refused(port: int) -> None:
    assert request(port, "GET", "/api/battles", headers={"Host": "example.com"})[0] == 403


def test_form_posts_from_other_sites_are_refused(port: int) -> None:
    headers = {"Content-Type": "text/plain"}
    assert request(port, "POST", "/api/battles", '{"seed": "7"}', headers)[0] == 400


def test_play_a_whole_game_through_the_port(port: int) -> None:
    update = start_game(port, {"seed": "3"})
    assert [unit["side"] for unit in update["events"][0]["units"]] == ["soldiers"] * 4
    game = f"/api/games/{update['game']}"
    assert request(port, "GET", f"{game}/events")[0] == 409
    while not update["over"]:
        update = give(port, update["game"], simple_order(update))
    recording = from_lines(request(port, "GET", f"{game}/events")[1])
    assert isinstance(recording[-1], BattleEnded)
    saved = json.loads(request(port, "GET", "/api/games")[1])
    assert next(save for save in saved if save["game"] == update["game"])["over"]


def shows(seed: int, text: str) -> bool:
    """Look for a seed in decimal digits, and in hexadecimal ones from both ends."""
    size = (seed.bit_length() + 7) // 8
    ends = (seed.to_bytes(size, "big").hex(), seed.to_bytes(size, "little").hex())
    return any(written in text.lower() for written in (str(seed), *ends))


# The digits of these cannot be in an answer by accident. The second one has all 256 bits.
@pytest.mark.parametrize("seed", [3141592653, MAX_SEED // 3 * 2 + 2**200 // 7])
def test_nobody_who_plays_is_told_the_seed_before_the_battle_is_over(
    port: int, saves: Path, seed: int
) -> None:
    told: list[str] = []
    statuses: set[int] = set()

    def ask(method: str, path: str, body: object = None) -> dict[str, Any]:
        sent = None if body is None else json.dumps(body)
        status, reply = request(port, method, path, sent, JSON)
        statuses.add(status)
        told.append(reply)
        return json.loads(reply)

    update = ask("POST", "/api/games", {"seed": str(seed)})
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
        ask("GET", f"{game}/events")
        update = ask("POST", f"{game}/orders", simple_order(update))
    ask("GET", game)
    ask("GET", "/api/games")
    ask("GET", "/api/games/999")
    ask("POST", "/api/games", {"again": 999})
    ask("POST", "/api/games", {"again": number, "seed": 1})
    assert throws > 0
    assert statuses == {200, 201, 400, 404, 409}
    assert not shows(seed, "\n".join(told))
    assert shows(seed, request(port, "GET", f"{game}/events")[1])


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ('{"type": "dance"}', 400),
        ('{"type": "overwatch"}', 400),
        ('{"type": "overwatch", "unit": 5}', 409),
        ('{"type": "shoot", "unit": 1, "target": 5}', 409),
    ],
)
def test_bad_orders_are_refused(port: int, body: str, expected: int) -> None:
    game = json.loads(request(port, "POST", "/api/games", '{"seed": "1"}', JSON)[1])["game"]
    status, reply = request(port, "POST", f"/api/games/{game}/orders", body, JSON)
    assert status == expected
    assert json.loads(reply)["error"]


def test_preview_a_grenade_through_the_port(port: int) -> None:
    update = json.loads(request(port, "POST", "/api/games", '{"seed": "1"}', JSON)[1])
    path = f"/api/games/{update['game']}/preview"
    choices = update["choices"][0]
    # Nobody can stand on water, so it is not among the tiles in an answer.
    at = next(step["to"] for step in choices["steps"] if step["to"] in choices["throws"])
    throw = {"type": "throw_grenade", "unit": choices["unit"], "at": at}
    status, body = request(port, "POST", path, json.dumps(throw), JSON)
    assert status == 200
    assert throw["at"] in json.loads(body)["tiles"]
    # A tile that is not offered, an order that is no throw, and a game that does not exist.
    for address, order, expected in (
        (path, throw | {"at": [-1, 0, 0]}, 409),
        (path, {"type": "overwatch", "unit": choices["unit"]}, 400),
        ("/api/games/999/preview", throw, 404),
    ):
        status, body = request(port, "POST", address, json.dumps(order), JSON)
        assert status == expected
        assert json.loads(body)["error"]


@pytest.mark.parametrize("path", ["/api/games/999", "/api/games/999/events", "/api/games/../x"])
def test_unknown_games_are_not_found(port: int, path: str) -> None:
    assert request(port, "GET", path)[0] == 404
