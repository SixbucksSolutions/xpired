"""The engine's local network port.

GET  /api/battles              List the battles fought since the engine started
POST /api/battles {"seed": 7}  Fight a battle and return its summary
GET  /api/battles/ID/events    Return a battle's recording, one event per line

The engine listens on this computer only.
"""

import json
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socket import socket
from threading import Lock
from typing import Any

from xpired import codec
from xpired.battle import Battle
from xpired.bots import play
from xpired.dice import MAX_SEED
from xpired.scenario import night_farm_battle

HOST = "127.0.0.1"
DEFAULT_PORT = 8770
LOCAL_NAMES = {"127.0.0.1", "localhost"}
MAX_BODY = 1_000


class Engine:
    """The battles this process has fought."""

    def __init__(self) -> None:
        self._battles: dict[int, Battle] = {}
        self._lock = Lock()

    def fight(self, seed: int) -> dict[str, Any]:
        battle = play(night_farm_battle(seed))
        with self._lock:
            battle_id = len(self._battles) + 1
            self._battles[battle_id] = battle
        return self._summary(battle_id, battle)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._summary(key, battle) for key, battle in self._battles.items()]

    def recording(self, battle_id: str) -> str | None:
        with self._lock:
            battle = self._battles.get(int(battle_id)) if battle_id.isdecimal() else None
        return codec.to_lines(battle.events) if battle else None

    @staticmethod
    def _summary(battle_id: int, battle: Battle) -> dict[str, Any]:
        ended = battle.ended
        return {
            "id": battle_id,
            "map": battle.setup.map.name,
            "seed": battle.setup.seed,
            "events": len(battle.events),
            "winner": ended.winner if ended else None,
            "turn": battle.turn,
        }


class Handler(BaseHTTPRequestHandler):
    server_version = "Xpired"

    def __init__(
        self,
        engine: Engine,
        request: socket,
        client_address: tuple[str, int],
        server: ThreadingHTTPServer,
    ) -> None:
        # The base class answers the request before its own __init__ returns.
        self._engine = engine
        super().__init__(request, client_address, server)

    def do_GET(self) -> None:
        if not self._from_this_computer():
            return
        match self.path.split("/")[1:]:
            case ["api", "battles"]:
                self._send_json(HTTPStatus.OK, self._engine.list())
            case ["api", "battles", battle_id, "events"]:
                recording = self._engine.recording(battle_id)
                if recording is None:
                    self._send_error(HTTPStatus.NOT_FOUND, "There is no such battle.")
                else:
                    self._send(HTTPStatus.OK, "application/x-ndjson", recording)
            case _:
                self._send_error(HTTPStatus.NOT_FOUND, "There is nothing at this address.")

    def do_POST(self) -> None:
        if not self._from_this_computer():
            return
        if self.path != "/api/battles":
            self._send_error(HTTPStatus.NOT_FOUND, "There is nothing at this address.")
            return
        seed = self._read_seed()
        if seed is None:
            message = f"Send JSON with a whole-number seed from 0 to {MAX_SEED}."
            self._send_error(HTTPStatus.BAD_REQUEST, message)
        else:
            self._send_json(HTTPStatus.CREATED, self._engine.fight(seed))

    def _from_this_computer(self) -> bool:
        """Refuse requests a web page sends under another site's name."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        if host in LOCAL_NAMES:
            return True
        self._send_error(HTTPStatus.FORBIDDEN, "The engine answers this computer only.")
        return False

    def _read_seed(self) -> int | None:
        if self.headers.get_content_type() != "application/json":
            return None
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or int(length) > MAX_BODY:
            return None
        try:
            seed = json.loads(self.rfile.read(int(length)))["seed"]
        except ValueError, KeyError, TypeError:
            return None
        return seed if type(seed) is int and 0 <= seed <= MAX_SEED else None

    def _send_json(self, status: HTTPStatus, body: object) -> None:
        self._send(status, "application/json", json.dumps(body))

    def _send_error(self, status: HTTPStatus, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send(self, status: HTTPStatus, content_type: str, body: str) -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((HOST, port), partial(Handler, Engine()))


def serve(port: int) -> int:
    with make_server(port) as running:
        print(f"Engine ready at http://{HOST}:{running.server_port}", flush=True)
        try:
            running.serve_forever()
        except KeyboardInterrupt:
            print("Engine stopped")
    return 0
