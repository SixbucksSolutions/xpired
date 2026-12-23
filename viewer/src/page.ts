import type { Perspective } from "./draw.ts";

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

/** Run something that may fail and show the reason on the page. */
export async function attempt(action: () => Promise<void>): Promise<void> {
  try {
    await action();
  } catch (error) {
    say(error instanceof Error ? error.message : "Something went wrong.");
  }
}

/** Return whose eyes to look through. A person who is playing always sees what the soldiers do. */
export function chosenPerspective(playing: boolean): Perspective {
  if (playing) {
    return "soldiers";
  }
  const side = page.side.value === "aliens" ? "aliens" : "soldiers";
  return page.fog.checked ? side : "everything";
}
