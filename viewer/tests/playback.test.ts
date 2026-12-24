import assert from "node:assert/strict";
import { test } from "node:test";

import { Playback } from "../src/playback.ts";

const MOMENTS = [
  { count: 1, duration: 100 },
  { count: 4, duration: 600 },
  { count: 6, duration: 0 },
];

void test("A battle plays at the speed that was chosen, and stops at its end", (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const shown: number[] = [];
  let speed = 1;
  const playback: Playback = new Playback(
    () => {
      shown.push(playback.count);
    },
    () => speed,
  );
  playback.load(MOMENTS, 0);
  playback.play();
  context.mock.timers.tick(99);
  assert.deepEqual([playback.count, playback.playing], [1, true]);
  speed = 2;
  context.mock.timers.tick(1);
  assert.equal(playback.count, 4);
  context.mock.timers.tick(299);
  assert.deepEqual([playback.count, playback.atEnd], [4, false]);
  context.mock.timers.tick(1);
  assert.deepEqual([playback.count, playback.atEnd, playback.playing], [6, true, false]);
  assert.equal(shown.at(-1), 6);
  // Playing again starts from the beginning.
  playback.toggle();
  assert.deepEqual([playback.count, playback.playing], [1, true]);
  playback.toggle();
  context.mock.timers.tick(10_000);
  assert.deepEqual([playback.count, playback.playing], [1, false]);
});

void test("Going to an event or a step stops there, and never leaves the battle", () => {
  let redrawn = 0;
  const playback = new Playback(
    () => {
      redrawn += 1;
    },
    () => 1,
  );
  assert.deepEqual([playback.count, playback.atEnd], [0, true]);
  playback.load(MOMENTS, 9);
  assert.equal(playback.count, 6);
  const goTo = [1, 2, 4, 5].map((count) => {
    playback.goToEvent(count);
    return playback.index;
  });
  assert.deepEqual(goTo, [0, 1, 1, 2]);
  playback.step(1);
  assert.equal(playback.index, 2);
  playback.step(-5);
  assert.equal(playback.index, 0);
  assert.equal(redrawn, 7);
});
