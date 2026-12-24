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

/** Return the engine's own explanation of a refusal, if it gave one. */
function explanation(reply: unknown): string | null {
  const explained = typeof reply === "object" && reply !== null && "error" in reply;
  return explained ? String(reply.error) : null;
}

async function ask(path: string, body?: object): Promise<string> {
  const options =
    body === undefined ? {} : { method: "POST", headers: JSON_HEADERS, body: JSON.stringify(body) };
  const response = await fetch(path, options).catch(() => null);
  const text = (await response?.text()) ?? "";
  if (response?.ok !== true) {
    throw new Error(explanation(parse(text)) ?? ENGINE_DOWN);
  }
  return text;
}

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

/** The seed that a person typed. Without one, the engine chooses it and does not tell. */
export interface Seed {
  readonly seed?: string;
}

/** Ask the engine to let two bots fight a battle, and return its recording. */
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

/** Start the same battle as another game, as a new one. */
export async function startAgain(game: number): Promise<PlayerUpdate> {
  return askForUpdate("/api/games", { again: game });
}

export async function loadGame(game: number): Promise<PlayerUpdate> {
  return askForUpdate(`/api/games/${game}`);
}

export async function giveOrder(game: number, order: Order): Promise<PlayerUpdate> {
  return askForUpdate(`/api/games/${game}/orders`, order);
}

function isBlast(reply: unknown): reply is Blast {
  return typeof reply === "object" && reply !== null && "tiles" in reply && "units" in reply;
}

/** Ask what a grenade would do, without throwing it. */
export async function previewThrow(game: number, order: ThrowGrenade): Promise<Blast> {
  const reply = parse(await ask(`/api/games/${game}/preview`, order));
  if (!isBlast(reply)) {
    throw new Error("The engine sent an unexpected reply.");
  }
  return reply;
}

/** Return the full recording of a finished game, including what the soldiers never saw. */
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
