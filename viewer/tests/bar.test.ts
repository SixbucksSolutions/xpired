import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { showOrders } from "../src/bar.ts";
import type { Order, UnitChoices } from "../src/events.ts";
import { drawAim } from "../src/overlay.ts";
import { parseRecording } from "../src/recording.ts";
import { known, stateAfter } from "../src/state.ts";
import type { Part } from "./screen.ts";
import { emptyPart, paper } from "./screen.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);
const state = stateAfter(recording, 1);
const [soldier] = recording.setup.units;
const [first, second] = recording.setup.units.filter(({ side }) => side === "aliens");
const doors = recording.setup.map.obstacles.filter(({ starts_open: open }) => open !== null);
assert.ok(soldier && first && second);

const CHOICES: UnitChoices = {
  unit: soldier.id,
  actions: 1,
  ammo: 1,
  grenades: soldier.grenades,
  steps: [],
  shots: [
    { chance: 65, cover: 20, critical: 10, flanked: false, target: first.id },
    { chance: 30, cover: 40, critical: 0, flanked: false, target: second.id },
  ],
  throws: [],
  overwatch: true,
  reload: false,
  doors: doors.slice(0, 2).map(({ id }) => id),
};

/** Show the bar, and return its buttons and what they have ordered so far. */
function bar(choices: UnitChoices): {
  readonly buttons: readonly Part[];
  readonly given: readonly (Order | "throw")[];
} {
  const { element, part } = emptyPart();
  const given: (Order | "throw")[] = [];
  showOrders(
    element,
    { choices, state, throwing: false, unfinished: true },
    {
      give: (order) => {
        given.push(order);
      },
      toggleThrow: () => {
        given.push("throw");
      },
    },
  );
  return { buttons: part.parts.slice(1), given };
}

void test("Every button gives the order that is written on it", () => {
  const { buttons, given } = bar(CHOICES);
  const [door, other] = CHOICES.doors;
  assert.ok(door !== undefined && other !== undefined);
  const unit = soldier.id;
  const expected: readonly (readonly [RegExp, Order | null])[] = [
    [
      new RegExp(`^Shoot ${first.name}, 65% low cover, 10% critical$`, "u"),
      { type: "shoot", unit, target: first.id },
    ],
    [
      new RegExp(`^Shoot ${second.name}, 30% high cover, 0% critical$`, "u"),
      { type: "shoot", unit, target: second.id },
    ],
    [/^Grenade/u, null],
    [/^Overwatch/u, { type: "overwatch", unit }],
    [/^Reload/u, null],
    [/^Open door \(D\)/u, { type: "use_door", unit, door }],
    [/^Open door /u, { type: "use_door", unit, door: other }],
    [/^End turn/u, { type: "end_turn" }],
  ];
  assert.equal(buttons.length, expected.length);
  for (const [index, [text, order]] of expected.entries()) {
    const button = buttons[index];
    assert.match(button?.text ?? "", text);
    assert.equal(button?.disabled, order === null);
    if (order !== null) {
      button.click();
      assert.deepEqual(given.at(-1), order);
    }
  }
  const { buttons: ready, given: thrown } = bar({ ...CHOICES, throws: [[5, 5, 0]] });
  ready[2]?.click();
  assert.deepEqual(thrown, ["throw"]);
});

void test("The chance to hit stands beside the enemy it is about", () => {
  const { context, drawn } = paper(recording.setup.map);
  drawAim(context, state, { blast: null, choices: CHOICES, hover: null, throwing: false }, 0);
  const labels = drawn.filter((line) => line.startsWith("fillText"));
  const places = [first, second].map(({ id }) => known(state.units, id).position);
  assert.deepEqual(
    labels,
    ["65%", "30%"].map((text, index) => {
      const [x = 0, y = 0] = places[index] ?? [];
      const above = y === 0 ? 1 : -1;
      return `fillText(${JSON.stringify([text, (x + 0.5) * 30, (y + 0.5 + above) * 30])})`;
    }),
  );
});
