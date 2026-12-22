const ENGINE_DOWN = "The engine is not answering. Start it with: uv run xpired serve";

async function ask(path: string, options?: RequestInit): Promise<string> {
  const response = await fetch(path, options).catch(() => null);
  if (response?.ok !== true) {
    throw new Error(ENGINE_DOWN);
  }
  return response.text();
}

/** Ask the engine to fight a battle and return its recording. */
export async function fightBattle(seed: number): Promise<string> {
  const reply: unknown = JSON.parse(
    await ask("/api/battles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ seed }),
    }),
  );
  if (typeof reply !== "object" || reply === null || !("id" in reply)) {
    throw new Error("The engine sent an unexpected reply.");
  }
  return ask(`/api/battles/${String(reply.id)}/events`);
}
