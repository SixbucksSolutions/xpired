import "./style.css";

import type { Seed } from "./engine.ts";
import { fightBattle, listGames, loadGame, startAgain, startGame } from "./engine.ts";
import { attempt, page } from "./page.ts";
import { changeFloor } from "./panels.ts";
import {
  clickMap,
  currentGame,
  give,
  giveSimple,
  hoverOver,
  openGame,
  openRecording,
  playback,
  refreshSaves,
  select,
  selectNext,
  show,
  skip,
  toggleThrow,
} from "./session.ts";

/** Return the seed the person typed, or nothing. Only the server says whether it is one. */
function typedSeed(): Seed {
  const seed = page.seed.value.trim();
  return seed === "" ? {} : { seed };
}

/** Start something with the seed the person typed. It counts once, and stays when it is refused. */
async function withSeed<Reply>(start: (seed: Seed) => Promise<Reply>): Promise<Reply> {
  const reply = await start(typedSeed());
  page.seed.value = "";
  // Otherwise, the next letter for the soldiers would go into the field.
  page.seed.blur();
  return reply;
}

async function watchBots(): Promise<void> {
  openRecording(await withSeed(fightBattle));
  await refreshSaves();
}

/** Go back to the last unfinished game, or start one. */
async function begin(): Promise<void> {
  const games = await listGames();
  const unfinished = games.find(({ over, playable }) => playable && !over);
  await openGame(
    unfinished === undefined ? await withSeed(startGame) : await loadGame(unfinished.game),
  );
}

/**
 * Start the battle on screen again. If the person typed a seed, start a new battle with it instead:
 * a game if a person plays or played the one on screen, and otherwise one between bots.
 */
async function restart(): Promise<void> {
  const game = currentGame();
  const typed = "seed" in typedSeed();
  if (game === null && typed) {
    await watchBots();
  } else if (game === null) {
    playback.goTo(0);
    playback.play();
  } else {
    await openGame(await (typed ? withSeed(startGame) : startAgain(game)));
  }
}

const KEYS: ReadonlyMap<string, () => void> = new Map([
  ["g", toggleThrow],
  [
    "o",
    (): void => {
      giveSimple("overwatch");
    },
  ],
  [
    "r",
    (): void => {
      giveSimple("reload");
    },
  ],
  [
    "e",
    (): void => {
      give({ type: "end_turn" });
    },
  ],
  [
    "d",
    (): void => {
      giveSimple("use_door");
    },
  ],
  ["n", selectNext],
  [
    "t",
    (): void => {
      page.heights.checked = !page.heights.checked;
      show();
    },
  ],
  [
    "f",
    (): void => {
      changeFloor(page.level, 1);
      show();
    },
  ],
  [
    "v",
    (): void => {
      changeFloor(page.level, -1);
      show();
    },
  ],
  [
    "ArrowLeft",
    (): void => {
      playback.step(-1);
    },
  ],
  [
    "ArrowRight",
    (): void => {
      playback.step(1);
    },
  ],
]);

function pressSpace(): void {
  if (currentGame() === null) {
    playback.toggle();
  } else {
    skip();
  }
}

page.start.addEventListener("submit", (event) => {
  event.preventDefault();
  const bots = event.submitter?.id === "watch";
  event.submitter?.blur();
  void attempt(async () => {
    await (bots ? watchBots() : openGame(await withSeed(startGame)));
  });
});
page.restart.addEventListener("click", () => {
  page.restart.blur();
  void attempt(restart);
});
page.saves.addEventListener("change", () => {
  const game = Number(page.saves.value);
  page.saves.blur();
  if (game > 0) {
    void attempt(async () => {
      await openGame(await loadGame(game));
    });
  }
});
page.file.addEventListener("change", () => {
  const file = page.file.files?.item(0);
  if (file) {
    void attempt(async () => {
      openRecording(await file.text());
      page.file.value = "";
    });
  }
});
page.play.addEventListener("click", () => {
  playback.toggle();
});
page.back.addEventListener("click", () => {
  playback.step(-1);
});
page.forward.addEventListener("click", () => {
  playback.step(1);
});
page.position.addEventListener("input", () => {
  playback.goTo(page.position.valueAsNumber);
});
page.side.addEventListener("change", show);
page.fog.addEventListener("change", () => {
  // Without this, Space would switch the fog again instead of pausing the battle.
  page.fog.blur();
  show();
});
page.level.addEventListener("change", show);
page.heights.addEventListener("change", () => {
  page.heights.blur();
  show();
});
page.speed.addEventListener("change", () => {
  playback.schedule();
});
page.log.addEventListener("click", (event) => {
  const button = event.target instanceof Element ? event.target.closest("button") : null;
  const count = Number(button?.dataset["count"]);
  if (count > 0) {
    playback.goToEvent(count);
  }
});
page.soldiers.addEventListener("click", (event) => {
  if (event.target instanceof HTMLButtonElement) {
    select(Number(event.target.dataset["unit"]));
  }
});
page.canvas.addEventListener("click", clickMap);
page.canvas.addEventListener("pointermove", hoverOver);
page.canvas.addEventListener("pointerleave", () => {
  hoverOver(null);
});
document.addEventListener("keydown", (event) => {
  const typing =
    event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement;
  if (typing || event.ctrlKey || event.altKey || event.metaKey) {
    return;
  }
  if (event.key === " " && !(event.target instanceof HTMLButtonElement)) {
    event.preventDefault();
    pressSpace();
  }
  // Letters work with Caps Lock on, while names such as ArrowLeft keep their capitals.
  KEYS.get(event.key.length === 1 ? event.key.toLowerCase() : event.key)?.();
});

void attempt(begin);
