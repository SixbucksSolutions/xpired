import http.client
import json
from collections.abc import Iterator
from pathlib import Path
from threading import Thread

import pytest

from xpired.codec import from_lines
from xpired.events import BattleEnded
from xpired.server import make_server

JSON = {"Content-Type": "application/json"}


@pytest.fixture(scope="module")
def port(tmp_path_factory: pytest.TempPathFactory) -> Iterator[int]:
    saves: Path = tmp_path_factory.mktemp("saves")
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


def test_fight_a_battle_and_fetch_its_recording(port: int) -> None:
    status, body = request(port, "POST", "/api/battles", '{"seed": 7}', JSON)
    summary = json.loads(body)
    assert status == 201
    assert summary["seed"] == 7
    assert summary in json.loads(request(port, "GET", "/api/battles")[1])
    status, recording = request(port, "GET", f"/api/battles/{summary['id']}/events")
    assert status == 200
    assert len(from_lines(recording)) == summary["events"]


@pytest.mark.parametrize(
    "body", ["", "seed", "[]", "{}", '{"seed": -1}', '{"seed": 1.5}', '{"seed": true}']
)
def test_bad_seeds_are_refused(port: int, body: str) -> None:
    status, reply = request(port, "POST", "/api/battles", body, JSON)
    assert status == 400
    assert json.loads(reply)["error"]


@pytest.mark.parametrize("path", ["/", "/api/battles/999/events", "/api/battles/x/events"])
def test_unknown_addresses_are_not_found(port: int, path: str) -> None:
    assert request(port, "GET", path)[0] == 404


def test_other_host_names_are_refused(port: int) -> None:
    assert request(port, "GET", "/api/battles", headers={"Host": "example.com"})[0] == 403


def test_form_posts_from_other_sites_are_refused(port: int) -> None:
    headers = {"Content-Type": "text/plain"}
    assert request(port, "POST", "/api/battles", '{"seed": 7}', headers)[0] == 400


def test_play_a_whole_game_through_the_port(port: int) -> None:
    status, body = request(port, "POST", "/api/games", '{"seed": 3}', JSON)
    update = json.loads(body)
    assert status == 201
    assert [unit["side"] for unit in update["events"][0]["units"]] == ["soldiers"] * 4
    game = f"/api/games/{update['game']}"
    assert request(port, "GET", f"{game}/events")[0] == 409
    while not update["over"]:
        # Stand still, shoot whatever comes into view and wait for the rest.
        order: dict[str, object] = {"type": "end_turn"}
        for unit in update["choices"]:
            if unit["shots"]:
                target = unit["shots"][0]["target"]
                order = {"type": "shoot", "unit": unit["unit"], "target": target}
            elif unit["reload"]:
                order = {"type": "reload", "unit": unit["unit"]}
            elif unit["overwatch"]:
                order = {"type": "overwatch", "unit": unit["unit"]}
        status, body = request(port, "POST", f"{game}/orders", json.dumps(order), JSON)
        assert status == 200
        update = json.loads(body)
    recording = from_lines(request(port, "GET", f"{game}/events")[1])
    assert isinstance(recording[-1], BattleEnded)
    saved = json.loads(request(port, "GET", "/api/games")[1])
    assert next(save for save in saved if save["game"] == update["game"])["over"]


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
    game = json.loads(request(port, "POST", "/api/games", '{"seed": 1}', JSON)[1])["game"]
    status, reply = request(port, "POST", f"/api/games/{game}/orders", body, JSON)
    assert status == expected
    assert json.loads(reply)["error"]


def test_preview_a_grenade_through_the_port(port: int) -> None:
    update = json.loads(request(port, "POST", "/api/games", '{"seed": 1}', JSON)[1])
    path = f"/api/games/{update['game']}/preview"
    choices = update["choices"][0]
    throw = {"type": "throw_grenade", "unit": choices["unit"], "at": choices["throws"][0]}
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
