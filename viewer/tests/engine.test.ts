import assert from "node:assert/strict";
import { test } from "node:test";

import { giveOrder, listGames } from "../src/engine.ts";

void test("Whoever plays reads why something failed", async (context) => {
  const answers = [
    new Response('{"error":"Vega is out of ammunition."}', { status: 400 }),
    new Response("<html>", { status: 502 }),
    new Response("{}"),
    new Response('{"choices":[],"events":[]}'),
    new Response("null"),
  ];
  const { mock } = context.mock.method(globalThis, "fetch", async () => {
    const answer = answers.shift();
    if (answer === undefined) {
      throw new TypeError("Nobody answers.");
    }
    return answer;
  });
  const order = { type: "end_turn" } as const;
  await assert.rejects(giveOrder(3, order), /^Error: Vega is out of ammunition\.$/u);
  await assert.rejects(giveOrder(3, order), /engine is not answering/u);
  await assert.rejects(giveOrder(3, order), /unexpected reply/u);
  assert.deepEqual(await giveOrder(3, order), { choices: [], events: [] });
  assert.deepEqual(await listGames(), []);
  await assert.rejects(giveOrder(3, order), /engine is not answering/u);
  const [path, options] = mock.calls[0]?.arguments ?? [];
  assert.equal(path, "/api/games/3/orders");
  assert.deepEqual([options?.method, options?.body], ["POST", '{"type":"end_turn"}']);
});
