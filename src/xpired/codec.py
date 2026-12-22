"""Turn events into JSON lines and back.

Positions and edges become short lists. Orders and events carry a `type`.
"""

import dataclasses
import json
import types
import typing
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any, cast

from xpired.events import Event


class BadRecordingError(ValueError):
    """The text is not a recording this version can read."""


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
    if isinstance(hint, typing.TypeAliasType):
        return decode(hint.__value__, value)
    origin = typing.get_origin(hint)
    if isinstance(hint, types.UnionType) or origin is typing.Union:
        return _decode_union(typing.get_args(hint), value)
    if dataclasses.is_dataclass(hint):
        return _decode_dataclass(hint, value)
    if origin is tuple or is_named_tuple(hint):
        return _decode_list(hint, value)
    if type(value) is hint or (origin is typing.Literal and value in typing.get_args(hint)):
        return value
    raise _mismatch(hint, value)


def _mismatch(hint: Any, value: Any) -> BadRecordingError:
    name = getattr(hint, "__name__", hint)
    return BadRecordingError(f"Expected {name}, but found {value!r:.80}.")


def _decode_list(hint: Any, value: Any) -> tuple[Any, ...]:
    if not isinstance(value, list):
        raise _mismatch(hint, value)
    items = cast("list[Any]", value)
    if not is_named_tuple(hint):
        item_hint = typing.get_args(hint)[0]
        return tuple(decode(item_hint, item) for item in items)
    if len(items) != len(hint._fields):
        raise _mismatch(hint, value)
    return hint(*(decode(int, item) for item in items))


def _decode_union(choices: tuple[Any, ...], value: Any) -> Any:
    if value is None and types.NoneType in choices:
        return None
    if isinstance(value, dict) and "type" in value:
        tag = cast("dict[str, Any]", value)["type"]
        for choice in choices:
            if getattr(choice, "tag", None) == tag:
                return decode(choice, value)
        raise BadRecordingError(f"Unknown type {tag!r}.")
    rest = [choice for choice in choices if choice is not types.NoneType]
    if len(rest) == 1:
        return decode(rest[0], value)
    raise BadRecordingError(f"Expected something with a type, but found {value!r:.80}.")


def _decode_dataclass(cls: Any, value: Any) -> Any:
    if not isinstance(value, dict):
        raise _mismatch(cls, value)
    fields = cast("dict[str, Any]", value)
    hints = field_hints(cls)
    if set(fields) - {"type"} != set(hints):
        raise BadRecordingError(f"The fields of {cls.__name__} do not match: {value!r:.80}.")
    return cls(**{name: decode(hint, fields[name]) for name, hint in hints.items()})


def to_lines(events: Iterable[Event]) -> str:
    return "".join(json.dumps(encode(event), separators=(",", ":")) + "\n" for event in events)


def from_lines(text: str) -> list[Event]:
    events: list[Event] = []
    for number, line in enumerate(text.splitlines(), start=1):
        try:
            events.append(decode(Event, json.loads(line)))
        except ValueError as error:
            raise BadRecordingError(f"Line {number}: {error}") from error
    return events


def save(path: Path, events: Iterable[Event]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_lines(events), encoding="utf-8", newline="\n")


def load(path: Path) -> list[Event]:
    return from_lines(path.read_text(encoding="utf-8"))
