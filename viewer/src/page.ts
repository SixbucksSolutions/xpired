import type { Perspective } from "./draw.ts";

/**
 * `kind` is a class itself, such as `HTMLButtonElement`, and not an object of it. So this can check
 * what the element is, and the compiler knows it from then on.
 */
function find<Kind extends Element>(id: string, kind: new () => Kind): Kind {
  const element = document.querySelector(`#${id}`);
  if (!(element instanceof kind)) {
    throw new TypeError(`The page is missing #${id}.`);
  }
  return element;
}

export const page = {
  canvas: find("map", HTMLCanvasElement),
  message: find("message", HTMLElement),
  heading: find("heading", HTMLElement),
  turn: find("turn", HTMLElement),
  start: find("start", HTMLFormElement),
  seed: find("seed", HTMLInputElement),
  restart: find("restart", HTMLButtonElement),
  saves: find("saves", HTMLSelectElement),
  file: find("file", HTMLInputElement),
  bar: find("bar", HTMLElement),
  play: find("play", HTMLButtonElement),
  back: find("back", HTMLButtonElement),
  forward: find("forward", HTMLButtonElement),
  position: find("position", HTMLInputElement),
  speed: find("speed", HTMLSelectElement),
  seeAs: find("see-as", HTMLElement),
  side: find("side", HTMLSelectElement),
  fogChoice: find("fog-choice", HTMLElement),
  fog: find("fog", HTMLInputElement),
  level: find("level", HTMLSelectElement),
  heights: find("heights", HTMLInputElement),
  log: find("log", HTMLOListElement),
  soldiers: find("soldiers", HTMLUListElement),
  aliens: find("aliens", HTMLUListElement),
};

export function say(message: string): void {
  page.message.textContent = message;
  page.message.hidden = message === "";
}

/**
 * Shows the person what went wrong. Whoever listens for a click cannot wait for an answer of the
 * server, so without this, nobody on the page would notice an error in `action`.
 */
export async function attempt(action: () => Promise<void>): Promise<void> {
  try {
    await action();
  } catch (error) {
    say(error instanceof Error ? error.message : "Something went wrong.");
  }
}

/** During a game, the page was never told what the aliens see, so there is nothing to choose. */
export function chosenPerspective(playing: boolean): Perspective {
  if (playing) {
    return "soldiers";
  }
  const side = page.side.value === "aliens" ? "aliens" : "soldiers";
  return page.fog.checked ? side : "everything";
}
