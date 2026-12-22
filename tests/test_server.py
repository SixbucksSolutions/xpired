import http.client
import json
from collections.abc import Iterator
from threading import Thread

import pytest

from xpired.codec import from_lines
from xpired.server import make_server

JSON = {"Content-Type": "application/json"}


@pytest.fixture(scope="module")
def port() -> Iterator[int]:
    with make_server(0) as running:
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
    assert "seed" in json.loads(reply)["error"]


@pytest.mark.parametrize("path", ["/", "/api/battles/999/events", "/api/battles/x/events"])
def test_unknown_addresses_are_not_found(port: int, path: str) -> None:
    assert request(port, "GET", path)[0] == 404


def test_other_host_names_are_refused(port: int) -> None:
    assert request(port, "GET", "/api/battles", headers={"Host": "example.com"})[0] == 403


def test_form_posts_from_other_sites_are_refused(port: int) -> None:
    headers = {"Content-Type": "text/plain"}
    assert request(port, "POST", "/api/battles", '{"seed": 7}', headers)[0] == 400
