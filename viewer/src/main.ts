import "./style.css";

import type { Perspective } from "./draw.ts";
import { draw, prepareCanvas } from "./draw.ts";
import { fightBattle } from "./engine.ts";
import { showLog, showSquad } from "./panels.ts";
import type { Recording } from "./recording.ts";
import { parseRecording } from "./recording.ts";
import { stateAfter } from "./state.ts";
import type { Moment } from "./timeline.ts";
import { currentAttack, findMoments, writeLog } from "./timeline.ts";
import type { LogLine } from "./words.ts";

const SEED_LIMIT = 2 ** 32;

interface Loaded {
  readonly recording: Recording;
  readonly moments: readonly Moment[];
  readonly log: readonly LogLine[];
  readonly context: CanvasRenderingContext2D;
}

function find<Kind extends Element>(id: string, kind: new () => Kind): Kind {
  const element = document.querySelector(`#${id}`);
  if (!(element instanceof kind)) {
    throw new TypeError(`The page is missing #${id}.`);
  }
  return element;
}

const page = {
  canvas: find("map", HTMLCanvasElement),
  message: find("message", HTMLElement),
  heading: find("heading", HTMLElement),
  turn: find("turn", HTMLElement),
  seed: find("seed", HTMLInputElement),
  fight: find("fight", HTMLFormElement),
  file: find("file", HTMLInputElement),
  play: find("play", HTMLButtonElement),
  back: find("back", HTMLButtonElement),
  forward: find("forward", HTMLButtonElement),
  position: find("position", HTMLInputElement),
  speed: find("speed", HTMLSelectElement),
  perspective: find("perspective", HTMLSelectElement),
  level: find("level", HTMLSelectElement),
  log: find("log", HTMLOListElement),
  soldiers: find("soldiers", HTMLUListElement),
  aliens: find("aliens", HTMLUListElement),
};

let loaded: Loaded | null = null;
let current = 0;
let playing = false;
let timer: ReturnType<typeof setTimeout> | undefined;

function selectedPerspective(): Perspective {
  const { value } = page.perspective;
  return value === "soldiers" || value === "aliens" ? value : "everything";
}

function show(): void {
  const moment = loaded?.moments[current];
  if (loaded === null || moment === undefined) {
    return;
  }
  const { recording, context } = loaded;
  const perspective = selectedPerspective();
  const state = stateAfter(recording, moment.count);
  draw(context, {
    map: recording.setup.map,
    state,
    attack: currentAttack(recording, moment.count),
    perspective,
    level: Number(page.level.value),
  });
  showSquad(page.soldiers, state, "soldiers", perspective);
  showSquad(page.aliens, state, "aliens", perspective);
  showLog(page.log, loaded.log, moment.count, perspective);
  page.turn.textContent = `Turn ${state.turn}, ${state.side}`;
  page.position.value = String(current);
  page.play.textContent = playing ? "Pause" : "Play";
}

function pause(): void {
  playing = false;
  clearTimeout(timer);
}

function goTo(index: number): void {
  const last = (loaded?.moments.length ?? 1) - 1;
  current = Math.min(Math.max(index, 0), last);
  if (current === last) {
    pause();
  }
  show();
}

function scheduleNext(): void {
  clearTimeout(timer);
  const moment = loaded?.moments[current];
  if (playing && moment !== undefined) {
    timer = setTimeout(
      () => {
        goTo(current + 1);
        scheduleNext();
      },
      moment.duration / Number(page.speed.value),
    );
  }
}

function play(): void {
  if (loaded === null) {
    return;
  }
  if (current === loaded.moments.length - 1) {
    current = 0;
  }
  playing = true;
  show();
  scheduleNext();
}

function togglePlay(): void {
  if (playing) {
    pause();
    show();
  } else {
    play();
  }
}

function step(change: number): void {
  pause();
  goTo(current + change);
}

function say(message: string): void {
  page.message.textContent = message;
  page.message.hidden = message === "";
}

function open(text: string): void {
  const recording = parseRecording(text);
  const { map, seed } = recording.setup;
  loaded = {
    recording,
    moments: findMoments(recording),
    log: writeLog(recording),
    context: prepareCanvas(page.canvas, map),
  };
  page.heading.textContent = `${map.name}, seed ${seed}`;
  page.seed.value = String(seed);
  page.position.max = String(loaded.moments.length - 1);
  current = 0;
  say("");
  play();
}

/** Run something that may fail and show the reason on the page. */
async function attempt(action: () => Promise<void>): Promise<void> {
  try {
    await action();
  } catch (error) {
    pause();
    say(error instanceof Error ? error.message : "Something went wrong.");
  }
}

function randomSeed(): number {
  return Math.floor(Math.random() * SEED_LIMIT);
}

page.fight.addEventListener("submit", (event) => {
  event.preventDefault();
  const again = event.submitter?.id === "again";
  const seed = again && page.seed.value !== "" ? page.seed.valueAsNumber : randomSeed();
  void attempt(async () => {
    open(await fightBattle(seed));
  });
});
page.file.addEventListener("change", () => {
  const file = page.file.files?.item(0);
  if (file) {
    void attempt(async () => {
      open(await file.text());
      page.file.value = "";
    });
  }
});
page.play.addEventListener("click", togglePlay);
page.back.addEventListener("click", () => {
  step(-1);
});
page.forward.addEventListener("click", () => {
  step(1);
});
page.position.addEventListener("input", () => {
  pause();
  goTo(page.position.valueAsNumber);
});
page.perspective.addEventListener("change", show);
page.level.addEventListener("change", show);
page.speed.addEventListener("change", scheduleNext);
page.log.addEventListener("click", (event) => {
  const button = event.target instanceof Element ? event.target.closest("button") : null;
  const count = Number(button?.dataset["count"]);
  if (loaded !== null && count > 0) {
    pause();
    goTo(loaded.moments.findIndex((moment) => moment.count >= count));
  }
});
document.addEventListener("keydown", (event) => {
  if (event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement) {
    return;
  }
  if (event.key === "ArrowLeft") {
    step(-1);
  } else if (event.key === "ArrowRight") {
    step(1);
  } else if (event.key === " " && !(event.target instanceof HTMLButtonElement)) {
    event.preventDefault();
    togglePlay();
  }
});

void attempt(async () => {
  open(await fightBattle(randomSeed()));
});
