/** The set of rules in the saved battle, for tests that need one. */

import { readFileSync } from "node:fs";

import { parseRecording } from "../src/recording.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");

export const { rules: RULES } = parseRecording(TEXT).setup;
