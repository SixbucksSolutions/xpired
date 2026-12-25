"""Asks the library of the finished game from Python, to know what the game should get and show."""

import ctypes
import json
import sys
from pathlib import Path
from typing import Any

from programs import GAME

LIBRARY = GAME.with_name("xpired_adapter.dll")


class Outside:
    """The SimMediator, without the game."""

    def __init__(self, saves: Path) -> None:
        self._library = ctypes.CDLL(str(LIBRARY))
        # A pointer and not `c_char_p`, which Python would turn into a text at once. Then nobody
        # could give it back.
        self._library.xpired_new.restype = ctypes.c_void_p
        self._library.xpired_ask.restype = ctypes.c_void_p
        self._adapter = ctypes.c_void_p()
        folder = str(saves).encode()
        self._take(self._library.xpired_new(folder, b"Python", ctypes.byref(self._adapter)))

    def _take(self, answer: int) -> str:
        text = ctypes.string_at(answer).decode()
        self._library.xpired_free_text(ctypes.c_void_p(answer))
        return text

    def ask(self, request: str) -> str:
        return self._take(self._library.xpired_ask(self._adapter, request.encode()))

    def answer(self, what: str, **fields: object) -> dict[str, Any]:
        """Ask for something that has to work."""
        answer = json.loads(self.ask(json.dumps({what: fields})))
        if "answer" not in answer:
            sys.exit(f"Outside of the game, {what!r} did not work: {answer}")
        return answer["answer"]

    def close(self) -> None:
        self._library.xpired_free(self._adapter)
