/**
 * Talks to the server in Python, `src/xpired/server.py`. The top of that file lists every address.
 *
 * Every function here returns a promise. When the server refuses something, the promise fails with
 * an `Error` that has the server's own words, and `attempt` in `page.ts` shows them.
 */

import type { Blast, GameSummary, Order, PlayerUpdate, ThrowGrenade } from "./events.ts";

const ENGINE_DOWN = "The engine is not answering. Start it with: uv run xpired serve";
const JSON_HEADERS = { "Content-Type": "application/json" };

function parse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function explanation(reply: unknown): string | null {
  const explained = typeof reply === "object" && reply !== null && "error" in reply;
  return explained ? String(reply.error) : null;
}

async function ask(path: string, body?: object): Promise<string> {
  const options =
    body === undefined ? {} : { method: "POST", headers: JSON_HEADERS, body: JSON.stringify(body) };
  // `fetch` fails only when nobody answers. A refusal is an answer like any other, with `ok` false.
  const response = await fetch(path, options).catch(() => null);
  const text = (await response?.text()) ?? "";
  if (response?.ok !== true) {
    throw new Error(explanation(parse(text)) ?? ENGINE_DOWN);
  }
  return text;
}

/**
 * `reply is PlayerUpdate` tells the compiler: if this returns true, treat it as one from now on. It
 * believes us, and only two fields are checked. The rest is up to the server.
 */
function isUpdate(reply: unknown): reply is PlayerUpdate {
  return typeof reply === "object" && reply !== null && "choices" in reply && "events" in reply;
}

async function askForUpdate(path: string, body?: object): Promise<PlayerUpdate> {
  const reply = parse(await ask(path, body));
  if (!isUpdate(reply)) {
    throw new Error("The engine sent an unexpected reply.");
  }
  return reply;
}

/** What a person typed, still as text. Without it, the server chooses a seed at random. */
export interface Seed {
  readonly seed?: string;
}

/** Lets two bots fight a whole battle, and returns its recording: one event on each line. */
export async function fightBattle(seed: Seed): Promise<string> {
  const reply = parse(await ask("/api/battles", seed));
  if (typeof reply !== "object" || reply === null || !("id" in reply)) {
    throw new Error("The engine sent an unexpected reply.");
  }
  return ask(`/api/battles/${String(reply.id)}/events`);
}

export async function startGame(seed: Seed): Promise<PlayerUpdate> {
  return askForUpdate("/api/games", seed);
}

export async function startAgain(game: number): Promise<PlayerUpdate> {
  return askForUpdate("/api/games", { again: game });
}

export async function loadGame(game: number): Promise<PlayerUpdate> {
  return askForUpdate(`/api/games/${game}`);
}

/** Returns only the events that are new. `startGame` and `loadGame` return all of them. */
export async function giveOrder(game: number, order: Order): Promise<PlayerUpdate> {
  return askForUpdate(`/api/games/${game}/orders`, order);
}

function isBlast(reply: unknown): reply is Blast {
  return typeof reply === "object" && reply !== null && "tiles" in reply && "units" in reply;
}

export async function previewThrow(game: number, order: ThrowGrenade): Promise<Blast> {
  const reply = parse(await ask(`/api/games/${game}/preview`, order));
  if (!isBlast(reply)) {
    throw new Error("The engine sent an unexpected reply.");
  }
  return reply;
}

/**
 * Everything that happened, also what the soldiers never saw. The server refuses until the battle
 * is over.
 */
export async function gameRecording(game: number): Promise<string> {
  return ask(`/api/games/${game}/events`);
}

function isList(reply: unknown): reply is readonly GameSummary[] {
  return Array.isArray(reply);
}

export async function listGames(): Promise<readonly GameSummary[]> {
  const reply = parse(await ask("/api/games"));
  return isList(reply) ? reply : [];
}
