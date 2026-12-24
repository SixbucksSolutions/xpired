"""What the browser game asks for, over HTTP and in JSON.

GET  /api/battles              List the battles fought since the server started
POST /api/battles {"seed": "7"} Fight a battle and return its summary. Without a seed, send {}
GET  /api/battles/ID/events    Return a battle's recording, one event per line

Two bots fight those battles. A person plays a game, one order at a time:

GET  /api/games                List the saved games. The one saved last comes first
POST /api/games {}             Start a game and return what the soldiers know and can do
POST /api/games {"seed": "7"}  Do the same with a seed that the person chose
POST /api/games {"again": 5}   Start the same battle as game 5 again, as a new game
GET  /api/games/ID             Load a game and return the same for where it left off
POST /api/games/ID/orders      Give an order and return what the soldiers learned from it
POST /api/games/ID/preview     Return what a grenade would do. Send the order that would throw it
GET  /api/games/ID/events      Return the full recording, once the battle is over

Without a seed, the server chooses one at random. It tells the seed only of a battle that is over,
because whoever knows it knows where the aliens start and what every die will roll.

The server listens on this computer only.
"""

import json
import secrets
from collections.abc import Callable
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import Lock
from typing import Any

from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import play
from xpired.dice import SEED_BITS, seed_from_text
from xpired.events import Order, ThrowGrenade
from xpired.games import GameError, Games, PlayerUpdate
from xpired.scenario import new_battle

HOST = "127.0.0.1"
DEFAULT_PORT = 8770
LOCAL_NAMES = {"127.0.0.1", "localhost"}
# The longest request that makes sense, in bytes.
MAX_BODY = 1_000
# How much of a request to read before refusing it for being too long, in bytes.
MOST_TO_READ = 100_000


class Engine:
    """The battles this process has fought, and the games people play.

    `_lock` protects the list of battles, because every request runs in a thread of its own.
    `Games` has a lock for itself.
    """

    def __init__(self, saves: Path) -> None:
        self.games = Games(saves)
        self._battles: dict[int, Battle] = {}
        self._lock = Lock()

    def fight(self, seed: int) -> dict[str, Any]:
        # This is the slow part, so it happens before taking the lock. Others do not have to wait.
        battle = play(new_battle(seed))
        with self._lock:
            battle_id = len(self._battles) + 1
            self._battles[battle_id] = battle
        return self._summary(battle_id, battle)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._summary(key, battle) for key, battle in self._battles.items()]

    def recording(self, battle_id: int) -> str:
        with self._lock:
            return codec.to_lines(self._battles[battle_id].events)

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
    """Answers one request. The server makes a new one of these each time.

    Only this computer can connect, but that is not enough. Any web page that is open in a browser
    here can make the browser send requests to this address too. So a page on another site is kept
    out in two ways:

    - **By name.** A site can point its own name at 127.0.0.1, and then the browser takes our
      answers for that site's own and lets the page read them (DNS rebinding). But the browser
      still says which name it asked for, in the header `Host`. `_from_this_computer` refuses every
      name that is not ours.
    - **By type.** A page may send a form or plain text to any site without asking. For JSON, the
      browser first asks the other server for permission, with a request called OPTIONS. This one
      never gives it. So `_read_json` insists on that type.
    """

    server_version = "Xpired"

    def __init__(
        self,
        engine: Engine,
        request: socket,
        client_address: tuple[str, int],
        server: ThreadingHTTPServer,
    ) -> None:
        # These come first, because the base class answers the request before its own `__init__`
        # returns.
        self._engine = engine
        self._body = b""
        super().__init__(request, client_address, server)

    def do_GET(self) -> None:
        self._answer(self._get)

    def do_POST(self) -> None:
        # Read the request even if it will be refused. Windows may drop the reply otherwise.
        length = self.headers.get("Content-Length", "")
        if length.isdecimal():
            self._body = self.rfile.read(min(int(length), MOST_TO_READ))
        self._answer(self._post)

    def _answer(self, respond: Callable[[list[str]], None]) -> None:
        """Answer a request, and turn everything that can go wrong into a status and a text.

        `respond` gets the address in parts, such as `["api", "games", "5"]` for `/api/games/5`.
        """
        if not self._from_this_computer():
            return
        try:
            respond(self.path.split("/")[1:])
        except codec.BadRecordingError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
        except (IllegalOrderError, GameError) as error:
            self._send_error(HTTPStatus.CONFLICT, str(error))
        except KeyError:
            self._send_error(HTTPStatus.NOT_FOUND, "There is no such battle.")

    def _get(self, path: list[str]) -> None:
        games = self._engine.games
        match path:
            case ["api", "battles"]:
                self._send_json(HTTPStatus.OK, self._engine.list())
            case ["api", "battles", number, "events"] if number.isdecimal():
                self._send_recording(self._engine.recording(int(number)))
            case ["api", "games"]:
                self._send_json(HTTPStatus.OK, [codec.encode(game) for game in games.list()])
            case ["api", "games", number] if number.isdecimal():
                self._send_json(HTTPStatus.OK, codec.encode(games.load(int(number))))
            case ["api", "games", number, "events"] if number.isdecimal():
                self._send_recording(games.recording(int(number)))
            case _:
                self._send_error(HTTPStatus.NOT_FOUND, "There is nothing at this address.")

    def _post(self, path: list[str]) -> None:
        games = self._engine.games
        match path:
            case ["api", "battles"]:
                self._send_json(HTTPStatus.CREATED, self._engine.fight(self._read_seed()))
            case ["api", "games"]:
                self._send_json(HTTPStatus.CREATED, codec.encode(self._start_game()))
            case ["api", "games", number, "orders"] if number.isdecimal():
                order = codec.decode(Order, self._read_json())
                self._send_json(HTTPStatus.OK, codec.encode(games.give(int(number), order)))
            case ["api", "games", number, "preview"] if number.isdecimal():
                throw = codec.decode(ThrowGrenade, self._read_json())
                self._send_json(HTTPStatus.OK, codec.encode(games.preview(int(number), throw)))
            case _:
                self._send_error(HTTPStatus.NOT_FOUND, "There is nothing at this address.")

    def _from_this_computer(self) -> bool:
        """Say whether the request was meant for this server by name, and refuse it if not."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        if host in LOCAL_NAMES:
            return True
        self._send_error(HTTPStatus.FORBIDDEN, "The engine answers this computer only.")
        return False

    def _read_json(self) -> object:
        if self.headers.get_content_type() != "application/json" or len(self._body) > MAX_BODY:
            raise codec.BadRecordingError(f"Send JSON of at most {MAX_BODY} characters.")
        try:
            return json.loads(self._body)
        except ValueError as error:
            raise codec.BadRecordingError("That is not JSON.") from error

    def _start_game(self) -> PlayerUpdate:
        games = self._engine.games
        body = self._read_json()
        match body:
            # A pattern for a dict also matches one with more in it, so the comparison makes sure
            # that there is nothing else. And `int(number)` also matches True, hence the check of
            # the type.
            case {"again": int(number)} if type(number) is int and body == {"again": number}:
                return games.start_again(number)
            case _:
                return games.start(_seed_in(body, ' or the number of a game to start "again"'))

    def _read_seed(self) -> int:
        return _seed_in(self._read_json())

    def _send_recording(self, recording: str) -> None:
        self._send(HTTPStatus.OK, "application/x-ndjson", recording)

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


def _seed_in(body: object, or_else: str = "") -> int:
    """Return the seed in a request, or one at random if the request is empty.

    `or_else` is what else could have been sent, for the text of the error.
    """
    if body == {}:
        return secrets.randbits(SEED_BITS)
    match body:
        # The comparison refuses anything beside the seed, as in `_start_game`.
        case {"seed": str(text)} if body == {"seed": text}:
            try:
                return seed_from_text(text)
            except ValueError as error:
                raise codec.BadRecordingError(str(error)) from error
        case _:
            message = f'Send {{}}, or only a "seed" as text, such as "7"{or_else}.'
            raise codec.BadRecordingError(message)


def make_server(port: int, saves: Path) -> ThreadingHTTPServer:
    """Make the server without starting it.

    It wants something to call with a request, an address and itself. `partial` makes that out of
    `Handler`, with the `Engine` filled in as the first argument.
    """
    return ThreadingHTTPServer((HOST, port), partial(Handler, Engine(saves)))


def serve(port: int, saves: Path) -> int:
    with make_server(port, saves) as running:
        print(f"Engine ready at http://{HOST}:{running.server_port}", flush=True)
        try:
            running.serve_forever()
        except KeyboardInterrupt:
            print("Engine stopped")
    return 0
