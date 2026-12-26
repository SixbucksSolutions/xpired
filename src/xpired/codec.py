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
    """This version cannot read the text of a recording or of a question."""


def encode(value: Any) -> Any:
    """Turn a value into what `json` can write.

    A dataclass becomes an object, with its `tag` as the first field, `type`, if it has one. Every
    tuple becomes a list, and that includes named ones: `Position(3, 4, 0)` is `[3, 4, 0]`.
    """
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
    """Say whether a type is a `NamedTuple`. They have no common base class to ask for."""
    return getattr(hint, "_fields", None) is not None


def decode(hint: Any, value: Any) -> Any:
    """Turn what `json` read into a value of a type, or say what does not fit."""
    return _reader(hint)(value)


@cache
def _reader(hint: Any) -> Reader:
    """Build a function that reads one type from JSON.

    JSON does not know our types: a position is only a list with three numbers in it. But the type
    hints of our classes say what belongs where, and Python lets a program look at them. So nobody
    writes a reader by hand, and a new field in an event can be read right away.

    Building goes from the outside in. For `tuple[Position, ...]`, `_list_reader` asks for a reader
    for `Position`. That is a `_row_reader`, which asks for one for each of its fields, here three
    times `int`. Each of them returns a function that remembers the smaller ones. Reading a list
    like `[[3, 4, 0]]` then only calls those functions, and looks at no type hint any more.

    - A name for another type, such as `Side`, is read like what it stands for.
    - A union, such as `Move | Shoot` or `int | None`, goes to `_union_reader`.
    - A dataclass is an object in JSON.
    - `tuple[X, ...]` is a list of any length.
    - A named tuple is a list with one item for each field.
    - `int`, `str`, `bool` and `Literal[...]` are the value itself, and `read` below checks it.

    `cache` keeps every reader, because a recording repeats the same few types on every line.
    """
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
        # `isinstance` would take True for an int, because in Python a bool is one.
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
    readers = [_reader(field) for field in field_hints(hint).values()]

    def read(value: Any) -> tuple[Any, ...]:
        if not isinstance(value, list) or len(cast("list[Any]", value)) != len(readers):
            raise _mismatch(hint, value)
        items = zip(readers, cast("list[Any]", value), strict=True)
        return hint(*(reader(item) for reader, item in items))

    return read


def _union_reader(choices: tuple[Any, ...]) -> Reader:
    """Read one of several types.

    The `type` in the JSON says which. Without tags, a union can only be one type or None.
    """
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
    """Read an object that has exactly the fields of a dataclass.

    It ignores the `type`. `_union_reader` has looked at that, and whoever asks for one dataclass
    alone, as the question what a grenade would do does, gets no check of it.
    """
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
    """Write one event on each line. Both sim engines write the same bytes.

    So there are no spaces, and letters outside of ASCII stay as they are.
    """

    def line(event: Event) -> str:
        return json.dumps(encode(event), separators=(",", ":"), ensure_ascii=False) + "\n"

    return "".join(map(line, events))


def lines_of(text: str) -> list[str]:
    # `splitlines` would also split at a few rare marks, such as U+2028, and a name can hold those.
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
    """Name another format before anything else, because its other fields can differ too.

    Only the first event has a format. All others pass.
    """
    fields = cast("dict[str, Any]", value) if isinstance(value, dict) else {}
    found = fields.get("format", FORMAT)
    if found != FORMAT:
        raise BadRecordingError(f"This sim engine reads format {FORMAT}, not {found!r:.80}.")


def save(path: Path, events: Iterable[Event]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_lines(events), encoding="utf-8", newline="\n")


def load(path: Path) -> list[Event]:
    return from_lines(path.read_text(encoding="utf-8"))
