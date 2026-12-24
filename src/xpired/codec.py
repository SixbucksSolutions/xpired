"""Turn events into JSON lines and back.

Positions, edges and tiles become short lists. Orders and events carry a `type`.
"""

import dataclasses
import json
import types
import typing
from collections.abc import Callable, Iterable
from functools import cache
from pathlib import Path
from typing import Any, cast

from xpired.events import FORMAT, Event

type Reader = Callable[[Any], Any]


class BadRecordingError(ValueError):
    """This version cannot read the text of a recording or of a request."""


def encode(value: Any) -> Any:
    if dataclasses.is_dataclass(value):
        tag = getattr(value, "tag", None)
        result = {"type": tag} if tag else {}
        for field in dataclasses.fields(value):
            result[field.name] = encode(getattr(value, field.name))
        return result
    if isinstance(value, tuple):
        return [encode(item) for item in cast("tuple[Any, ...]", value)]
    return value


@cache
def field_hints(cls: type) -> dict[str, Any]:
    """Return the type of each stored field, leaving out class-level tags."""
    hints = typing.get_type_hints(cls)
    if dataclasses.is_dataclass(cls):
        return {field.name: hints[field.name] for field in dataclasses.fields(cls)}
    return hints


def is_named_tuple(hint: Any) -> bool:
    return getattr(hint, "_fields", None) is not None


def decode(hint: Any, value: Any) -> Any:
    """Build a value of the given type from parsed JSON, or raise BadRecordingError."""
    return _reader(hint)(value)


@cache
def _reader(hint: Any) -> Reader:
    """Work out once how to read a type, because a recording repeats the same few types."""
    if isinstance(hint, typing.TypeAliasType):
        return _reader(hint.__value__)
    origin = typing.get_origin(hint)
    if isinstance(hint, types.UnionType) or origin is typing.Union:
        return _union_reader(typing.get_args(hint))
    if dataclasses.is_dataclass(hint):
        return _dataclass_reader(hint)
    if origin is tuple:
        return _list_reader(hint)
    if is_named_tuple(hint):
        return _row_reader(hint)
    choices = typing.get_args(hint) if origin is typing.Literal else ()

    def read(value: Any) -> Any:
        if type(value) is hint or value in choices:
            return value
        raise _mismatch(hint, value)

    return read


def _mismatch(hint: Any, value: Any) -> BadRecordingError:
    name = getattr(hint, "__name__", hint)
    return BadRecordingError(f"Expected {name}, but found {value!r:.80}.")


def _list_reader(hint: Any) -> Reader:
    read_item = _reader(typing.get_args(hint)[0])

    def read(value: Any) -> tuple[Any, ...]:
        if not isinstance(value, list):
            raise _mismatch(hint, value)
        return tuple(map(read_item, cast("list[Any]", value)))

    return read


def _row_reader(hint: Any) -> Reader:
    """Read a named tuple, which is saved as a list of its fields in order."""
    readers = [_reader(field) for field in field_hints(hint).values()]

    def read(value: Any) -> tuple[Any, ...]:
        if not isinstance(value, list) or len(cast("list[Any]", value)) != len(readers):
            raise _mismatch(hint, value)
        items = zip(readers, cast("list[Any]", value), strict=True)
        return hint(*(reader(item) for reader, item in items))

    return read


def _union_reader(choices: tuple[Any, ...]) -> Reader:
    tagged = {choice.tag: _reader(choice) for choice in choices if hasattr(choice, "tag")}
    rest = [_reader(choice) for choice in choices if choice is not types.NoneType]
    optional = types.NoneType in choices

    def read(value: Any) -> Any:
        if value is None and optional:
            return None
        if isinstance(value, dict) and "type" in value:
            tag = cast("dict[str, Any]", value)["type"]
            if isinstance(tag, str) and tag in tagged:
                return tagged[tag](value)
            raise BadRecordingError(f"Unknown type {tag!r}.")
        if len(rest) == 1:
            return rest[0](value)
        raise BadRecordingError(f"Expected something with a type, but found {value!r:.80}.")

    return read


def _dataclass_reader(cls: Any) -> Reader:
    readers = {name: _reader(hint) for name, hint in field_hints(cls).items()}

    def read(value: Any) -> Any:
        if not isinstance(value, dict):
            raise _mismatch(cls, value)
        fields = cast("dict[str, Any]", value)
        if fields.keys() - {"type"} != readers.keys():
            raise BadRecordingError(f"The fields of {cls.__name__} do not match: {value!r:.80}.")
        return cls(**{name: reader(fields[name]) for name, reader in readers.items()})

    return read


def to_lines(events: Iterable[Event]) -> str:
    """Write one line for each event.

    Letters outside of ASCII are not escaped, so that both sim engines write the same.
    """

    def line(event: Event) -> str:
        return json.dumps(encode(event), separators=(",", ":"), ensure_ascii=False) + "\n"

    return "".join(map(line, events))


def lines_of(text: str) -> list[str]:
    """Split a recording into lines. A name can hold marks where `splitlines` would split too."""
    return text.removesuffix("\n").split("\n") if text else []


def from_lines(text: str) -> list[Event]:
    events: list[Event] = []
    for number, line in enumerate(lines_of(text), start=1):
        try:
            value = json.loads(line)
            _check_format(value)
            events.append(decode(Event, value))
        except ValueError as error:
            raise BadRecordingError(f"Line {number}: {error}") from error
    return events


def _check_format(value: Any) -> None:
    """Name another format before anything else, because its other fields can differ too."""
    fields = cast("dict[str, Any]", value) if isinstance(value, dict) else {}
    found = fields.get("format", FORMAT)
    if found != FORMAT:
        raise BadRecordingError(f"This sim engine reads format {FORMAT}, not {found!r:.80}.")


def save(path: Path, events: Iterable[Event]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_lines(events), encoding="utf-8", newline="\n")


def load(path: Path) -> list[Event]:
    return from_lines(path.read_text(encoding="utf-8"))
