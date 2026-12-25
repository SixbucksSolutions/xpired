import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { BlastPreview, REST, describeElsewhere, describeFriends } from "../src/blast.ts";
import type { Blast, Position, ThrowGrenade } from "../src/events.ts";
import { parseRecording } from "../src/recording.ts";
import { stateAfter } from "../src/state.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const state = stateAfter(parseRecording(TEXT), 1);

function throwAt(x: number): ThrowGrenade {
  return { at: [x, 5, 0], type: "throw_grenade", unit: 1 };
}

function blastOn(...tiles: readonly Position[]): Blast {
  return { tiles, units: [], buildings: [] };
}

interface Question {
  readonly order: ThrowGrenade;
  readonly answer: (blast: Blast | null) => void;
}

/**
 * Makes a preview that asks the test and not a server. `withResolvers` gives a promise together
 * with the function that answers it. So a test decides when each answer comes, and in which order.
 */
function startPreview(): {
  readonly preview: BlastPreview;
  readonly questions: readonly Question[];
  readonly redraws: () => number;
} {
  const questions: Question[] = [];
  let redrawn = 0;
  const preview = new BlastPreview(
    async (order) => {
      const { promise, resolve } = Promise.withResolvers<Blast | null>();
      questions.push({ answer: resolve, order });
      return promise;
    },
    () => {
      redrawn += 1;
    },
  );
  return { preview, questions, redraws: () => redrawn };
}

/**
 * Lets all code run that has been waiting for an answer. It does not run at once when the answer is
 * there, but only when nothing else runs.
 */
async function settle(): Promise<void> {
  const { promise, resolve } = Promise.withResolvers<undefined>();
  setImmediate(resolve, undefined);
  await promise;
}

/**
 * In these tests, `setTimeout` uses a clock of the test's own. `tick(59)` moves it on by 59
 * milliseconds, and nobody has to wait.
 */
void test("The engine is asked once, when the pointer rests on a tile", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const { preview, questions, redraws } = startPreview();
  preview.aim(throwAt(1));
  context.mock.timers.tick(REST - 1);
  preview.aim(throwAt(2));
  context.mock.timers.tick(REST - 1);
  assert.equal(questions.length, 0);
  // The mouse moves within the same tile, and that does not start the wait again.
  preview.aim(throwAt(2));
  context.mock.timers.tick(1);
  assert.deepEqual(
    questions.map(({ order }) => order),
    [throwAt(2)],
  );
  assert.equal(preview.blast, null);
  const blast = blastOn([2, 5, 0]);
  questions[0]?.answer(blast);
  await settle();
  assert.equal(preview.blast, blast);
  assert.equal(redraws(), 1);
});

void test("An answer that comes after the pointer has moved on is dropped", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const { preview, questions, redraws } = startPreview();
  preview.aim(throwAt(1));
  context.mock.timers.tick(REST);
  preview.aim(throwAt(2));
  context.mock.timers.tick(REST);
  const late = blastOn([1, 5, 0]);
  const right = blastOn([2, 5, 0]);
  questions[1]?.answer(right);
  await settle();
  questions[0]?.answer(late);
  await settle();
  assert.equal(preview.blast, right);
  assert.equal(redraws(), 1);
});

void test("Putting the grenade away forgets the blast and any answer to come", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const { preview, questions, redraws } = startPreview();
  preview.aim(throwAt(1));
  context.mock.timers.tick(REST);
  preview.aim(null);
  questions[0]?.answer(blastOn([1, 5, 0]));
  await settle();
  assert.equal(preview.blast, null);
  assert.equal(redraws(), 0);
  preview.aim(throwAt(1));
  preview.aim(null);
  context.mock.timers.tick(REST);
  // The second grenade was put away before the wait was over, so nobody asked about it.
  assert.equal(questions.length, 1);
});

void test("Only friends of the thrower get a warning", () => {
  const all = [...state.units.values()].map(({ setup }) => setup);
  const [first, second] = all.filter(({ side }) => side === "soldiers");
  const enemy = all.find(({ side }) => side === "aliens");
  assert.ok(first && second && enemy);
  const { id } = first;
  assert.equal(describeFriends({ tiles: [], units: [enemy.id], buildings: [] }, state, id), null);
  assert.equal(
    describeFriends({ tiles: [], units: [id, second.id, enemy.id], buildings: [] }, state, id),
    `Hurts your own ${first.name} and ${second.name}!`,
  );
});

void test("Tiles on floors that are not showing are counted", () => {
  assert.equal(describeElsewhere(blastOn([1, 1, 0], [2, 1, 0]), 0), null);
  assert.equal(describeElsewhere(blastOn([1, 1, 0], [2, 1, 1]), 0), "Also hits 1 tile above");
  assert.equal(
    describeElsewhere(blastOn([1, 1, 0], [2, 1, 0], [2, 1, 1], [2, 1, 2]), 1),
    "Also hits 2 tiles below and 1 tile above",
  );
});
