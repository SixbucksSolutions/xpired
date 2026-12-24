import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { TeamBriefed } from "../src/events.ts";
import { parseRecording, recordingOfGame, titleOf } from "../src/recording.ts";
import { stateAfter } from "../src/state.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);

void test("Files that are not recordings are refused", () => {
  assert.throws(() => parseRecording("hello"), /Line 1 is not a battle event/u);
  assert.throws(() => parseRecording('{"type":"reloaded","unit":1}'), /not an Xpired recording/u);
  assert.throws(() => parseRecording(TEXT.replace(/"format":\d+/u, '"format":8')), /not 8/u);
});

void test("A game starts with what the soldiers were told, and a file with everything", () => {
  const [setup] = recording.events;
  assert.ok(setup?.type === "battle_started");
  const { format, map, max_turns: turns, rules, seed, units } = setup;
  const briefing: TeamBriefed = {
    type: "team_briefed",
    format,
    side: "soldiers",
    max_turns: turns,
    rules,
    map,
    units: units.filter(({ side }) => side === "soldiers"),
  };
  const game = recordingOfGame([briefing, ...recording.events.slice(1, 2)]);
  assert.equal(stateAfter(game, 1).units.size, briefing.units.length);
  assert.equal(titleOf(game), map.name);
  assert.equal(titleOf(recording), `${map.name}, seed ${seed}`);
  assert.throws(() => recordingOfGame(recording.events), /not start with what the soldiers know/u);
  assert.throws(() => recordingOfGame([{ ...briefing, format: 8 }]), /not 8/u);
  assert.throws(() => parseRecording(JSON.stringify(briefing)), /not an Xpired recording/u);
});
