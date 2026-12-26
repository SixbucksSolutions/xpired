"""What `engine/src/bin/answers.rs` does for a battle, with the sim engine in Python.

As a program, this takes the place of the Rust one. `python_program` starts it with a rule that is
wrong on purpose, to show that a comparison finds the mistake.
"""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, NamedTuple, cast

from rust_engine import Program, text
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import CAREFUL, HUNTER, Bot, view_for
from xpired.choices import Blast, UnitChoices, blast_of, choices_for
from xpired.dice import seed_from_text
from xpired.events import SIDES, BattleStarted, Event, Order, Side, ThrowGrenade
from xpired.scenario import new_battle

SOURCE = Path(__file__).parent.parent / "src" / "xpired"

TEMPERS = {"careful": CAREFUL, "hunter": HUNTER}
# Who plays each side when bots play a battle to its end.
PLAYERS: dict[Side, str] = {"soldiers": "careful", "aliens": "hunter"}

type Learned = dict[str, list[Event]]
type Refused = dict[str, str]


class _Marks(NamedTuple):
    """How many events there were at some moment: all of them, and those that each side learned.

    Everything after that is new.
    """

    events: int
    known: tuple[int, ...]


class BattleAnswers:
    def __init__(self, engine: type[Battle] = Battle, bot: type[Bot] = Bot) -> None:
        self._engine = engine
        self._bot = bot
        self._battle: Battle | None = None

    @property
    def battle(self) -> Battle:
        if self._battle is None:
            raise ValueError("There is no battle yet.")
        return self._battle

    def answer(self, question: dict[str, Any]) -> object:
        match question["ask"]:
            case "start_battle":
                return self.start(codec.decode(BattleStarted, question["setup"]))
            case "submit":
                return self.submit(codec.decode(Order, question["order"]), question["why"])
            case "choices":
                return self.choices()
            case "blast":
                return self.blast(codec.decode(ThrowGrenade, question["order"]))
            case "state":
                return self.state()
            case "bot_order":
                return self.bot_order(question["temper"])
            case "play":
                return self.play()
            case "new_battle":
                return new_battle(seed_from_text(question["seed"]))
            case unknown:
                raise ValueError(f"There is no question {unknown!r}.")

    def start(self, setup: BattleStarted) -> Learned:
        self._battle = self._engine(setup)
        return self._learned_since(_Marks(0, (0, 0)))

    def submit(self, order: Order, why: str) -> Learned | Refused:
        battle = self.battle
        before = _Marks(len(battle.events), tuple(len(battle.known[side]) for side in SIDES))
        try:
            battle.submit(order, why)
        except IllegalOrderError as error:
            return {"refused": str(error)}
        return self._learned_since(before)

    def _learned_since(self, before: _Marks) -> Learned:
        battle = self.battle
        learned: Learned = {"events": battle.events[before.events :]}
        for side, start in zip(SIDES, before.known, strict=True):
            learned[side] = battle.known[side][start:]
        return learned

    def choices(self) -> list[UnitChoices]:
        battle = self.battle
        if battle.ended:
            return []
        return [choices_for(battle, unit) for unit in battle.living(battle.active)]

    def blast(self, throw: ThrowGrenade) -> Blast | Refused:
        try:
            return blast_of(self.battle, throw)
        except IllegalOrderError as error:
            return {"refused": str(error)}

    def bot_order(self, temper: str) -> dict[str, object]:
        battle = self.battle
        bot = self._bot(battle.setup, battle.active, TEMPERS[temper])
        order, why = bot.next_order(view_for(battle, battle.active))
        return {"order": order, "why": why}

    def play(self) -> Learned:
        """Let bots play the battle to its end, and return all of it."""
        battle = self.battle
        bots = {
            side: self._bot(battle.setup, side, TEMPERS[temper]) for side, temper in PLAYERS.items()
        }
        while not battle.ended:
            bots[battle.active].give_order(battle)
        return self._learned_since(_Marks(0, (0, 0)))

    def state(self) -> dict[str, object]:
        """Return what is true in the battle now. Rust calls the same thing `State`.

        The dice are not in it, and neither is who caused a building to collapse.
        """
        battle, grid = self.battle, self.battle.map
        return {
            "turn": battle.turn,
            "active": battle.active,
            "units": [
                (
                    unit.id,
                    unit.position,
                    unit.hp,
                    unit.ammo,
                    len(unit.grenades),
                    unit.actions,
                    unit.overwatch,
                )
                for _, unit in sorted(battle.units.items())
            ],
            "obstacles": [(each, grid.obstacle_hp[each]) for each in sorted(grid.obstacles)],
            "open_doors": sorted(grid.open_doors),
            "unsafe": sorted(battle.unsafe()),
            **{side: self._knowledge_of(side) for side in SIDES},
        }

    def _knowledge_of(self, side: Side) -> dict[str, object]:
        battle = self.battle
        return {
            "sight": sorted(battle.sight[side]),
            "spotted": sorted(battle.spotted[side]),
            "last_known": sorted(battle.last_known[side].items()),
            "last_seen": sorted(battle.last_seen[side].items()),
            "occupied": sorted(battle.occupied(side)),
        }


def answer_line(answers: BattleAnswers, question: dict[str, Any]) -> str:
    """Answer a question like the Rust program does, which never stops because of a bad one."""
    try:
        return text(answers.answer(question))
    except (ValueError, LookupError) as error:
        return text(cast("object", {"error": str(error)}))


def python_program(module: str, right: str, wrong: str, program: Path = Path(__file__)) -> Program:
    """Start a copy of the sim engine in Python with one piece of its code replaced by another.

    A comparison that finds nothing is good news only if it would find something. To know that, we
    make a mistake on purpose, such as a shot that takes two rounds instead of one, and look whether
    the comparison notices. If it does not, there is a hole in it. This is called mutation testing,
    and works for every test. https://en.wikipedia.org/wiki/Mutation_testing

    `right` is the code to replace, in the file `module` of `src/xpired`. The mistake goes into a
    copy of that folder, so the real code never changes. PYTHONPATH makes the new program find the
    copy before it finds the real one.
    """
    code = (SOURCE / module).read_text(encoding="utf-8")
    if code.count(right) != 1:
        raise ValueError(f"{module} has this {code.count(right)} times and not once: {right}")
    changed = code.replace(right, wrong)
    # A copy that cannot even start would look like one with a mistake that was found.
    compile(changed, module, "exec")
    folder = Path(mkdtemp(prefix="xpired-mistake-"))
    shutil.copytree(SOURCE, folder / SOURCE.name)
    (folder / SOURCE.name / module).write_text(changed, encoding="utf-8")
    return Program([sys.executable, program], os.environ | {"PYTHONPATH": str(folder)}, folder)


def main() -> None:
    answers = BattleAnswers()
    for line in sys.stdin.buffer:
        sys.stdout.buffer.write(f"{answer_line(answers, json.loads(line))}\n".encode())
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
