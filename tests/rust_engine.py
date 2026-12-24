"""The sim engine in Rust as a program that answers questions, and what to do when it disagrees."""

import json
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import Any, Self, cast

ENGINE = Path(__file__).parent.parent / "engine"
DISAGREEMENTS = ENGINE / "target" / "disagreements"


class DisagreementError(AssertionError):
    """The two sim engines gave different answers."""


# What `Program.ask` returns when the program stopped instead of answering. The quotes belong to it,
# so that it is JSON like every other answer.
STOPPED = '"The program stopped without an answer."'


class Program:
    """A program that answers questions, one line of JSON for each.

    What a program reads from the keyboard is its standard input, and what it prints is its standard
    output. Here both are connected to this program instead: `ask` writes a line that the other one
    reads, and waits for the line that it prints. The other one does the same in a loop, and stops
    when there is no more input. In Rust, that is `engine/src/bin/answers.rs`.

    It would be simpler to start a program for each question. But a battle takes hundreds of
    questions, and this way it stays in the memory of the other program from one to the next. And
    lines of text work between any two languages.
    """

    def __init__(
        self,
        command: Sequence[str | Path],
        environment: Mapping[str, str] | None = None,
        folder: Path | None = None,
    ) -> None:
        """Start a program, with a folder made for it that is deleted at the end if it has one."""
        self._command = command
        self._environment = environment
        self._folder = folder
        self._process = self._start()

    def __enter__(self) -> Self:
        """Use the program in a `with` block, so that it also ends when something goes wrong."""
        return self

    def __exit__(self, *_: object) -> None:
        """Stop the program."""
        self.stop()

    def _start(self) -> subprocess.Popen[str]:
        return subprocess.Popen(  # noqa: S603  Only programs of this repository get here
            self._command,
            env=self._environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            encoding="utf-8",
        )

    def ask(self, question: dict[str, Any]) -> str:
        """Return the answer as text, because comparing text is much faster than reading it.

        A program that stops instead of answering has made a mistake too. It is started again, so
        that the next battle can still be compared.
        """
        questions, answers = self._process.stdin, self._process.stdout
        if questions is None or answers is None:
            raise RuntimeError("The program has no input or output.")
        # Writing to a program that is gone fails, unless the pipe has room for the whole question.
        # That room is much smaller on Windows than on Linux.
        with suppress(OSError):
            questions.write(text(question) + "\n")
            # What is written waits here until there is enough of it. Without this, the other
            # program would wait for the question, and this one for the answer, forever.
            questions.flush()
        # Only a program that has stopped gives an empty line.
        answer = answers.readline().rstrip("\n")
        if answer:
            return answer
        self._process.communicate()
        self._process = self._start()
        return STOPPED

    def peak_memory(self) -> int | None:
        """Return the most memory the program has had so far, in KiB, which only Linux tells.

        Linux calls it VmHWM, for "high water mark".
        """
        if sys.platform != "linux":
            return None
        status = Path(f"/proc/{self._process.pid}/status").read_text(encoding="utf-8")
        return next(int(row.split()[1]) for row in status.splitlines() if row.startswith("VmHWM"))

    def stop(self) -> None:
        # This closes the input, which tells the program to stop, and waits until it has.
        self._process.communicate()
        if self._folder:
            shutil.rmtree(self._folder)


class RustEngine(Program):
    """The Rust program, built from the code as it is now."""

    def __init__(self, program: str = "answers") -> None:
        build = ["cargo", "build", "--quiet", "--release", "--locked"]
        subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside
        name = f"{program}.exe" if sys.platform == "win32" else program
        super().__init__([ENGINE / "target" / "release" / name])


def text(value: object) -> str:
    """Write a value as JSON, exactly like `codec.to_lines` writes an event, and faster.

    `json` calls `_fields_of` for everything that it does not know itself, which are our
    dataclasses.
    """
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, default=_fields_of)


def _fields_of(value: object) -> dict[str, Any]:
    if not is_dataclass(value) or isinstance(value, type):
        raise TypeError(f"There is no JSON for {value!r:.80}.")
    tag = getattr(value, "tag", None)
    start = {"type": tag} if tag else {}
    return start | {field.name: getattr(value, field.name) for field in fields(value)}


def only_in(answer: object, other: object) -> object:
    """Leave out what is in both of two lists, because that is most of a long answer."""
    if not isinstance(answer, list) or not isinstance(other, list):
        return cast("object", answer)
    known = cast("list[object]", other)
    return [item for item in cast("list[object]", answer) if item not in known]


def save(name: str, questions: Sequence[object], python: object, rust: object) -> Path:
    """Save questions in the format of engine/tests/saved, with both answers to the last one."""
    DISAGREEMENTS.mkdir(parents=True, exist_ok=True)
    file = DISAGREEMENTS / f"{name.lower().replace(' ', '-')}.json"
    saved = {"questions": questions, "expected": python, "rust": rust}
    file.write_text(text(saved) + "\n", encoding="utf-8", newline="\n")
    return file


def verdict(failed: int) -> str:
    if not failed:
        return "The engines agree."
    return (
        f"The engines disagree {failed} times. Neither is right by default, so stop and follow "
        '"When they disagree" in docs/adr/0003-python-engine-as-witness.md.'
    )
