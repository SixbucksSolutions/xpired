/**
 * Where the page in the browser starts. It connects every button and key to what `session.ts` does.
 * Read that file next: its top says what happens between a click and the next picture. What happens
 * behind the server is in `docs/architecture.md#what-happens-on-every-order`, with a picture.
 *
 * If you know Rust and Python, most of TypeScript reads like them. These things do not:
 *
 * - Types are gone when the program runs. They help the compiler and check nothing that comes from
 *   outside. `recording.ts` and `engine.ts` look at such data themselves.
 * - `a ?? b` is `a.unwrap_or(b)`: it is `b` if `a` is null or undefined. `a?.b` is undefined if `a`
 *   is one of these, and goes on to `b` otherwise. So `f?.()` calls `f` only if there is one.
 * - A list has no bounds check. `list[9]` is undefined when there is no tenth item, so `?? 0` often
 *   stands behind it, even where the item is always there. The compiler asks for it.
 * - `===` compares lists and objects by identity, like `is` in Python. `[1, 2] === [1, 2]` is
 *   false.
 * - `async` functions run on the same thread as everything else. While one awaits an answer, the
 *   page goes on, and somebody can click. `void` in front of a call says: nobody waits for this.
 */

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

/** This does not check the text, because the server decides what is a seed. */
function typedSeed(): Seed {
  const seed = page.seed.value.trim();
  return seed === "" ? {} : { seed };
}

/**
 * If the server refuses the seed, `start` throws. Then the text stays, and the person can correct
 * it.
 */
async function withSeed<Reply>(start: (seed: Seed) => Promise<Reply>): Promise<Reply> {
  const reply = await start(typedSeed());
  page.seed.value = "";
  /*
   * `blur` takes the keyboard away from the field. Otherwise, the next G or R for the soldiers
   * would be typed into it.
   */
  page.seed.blur();
  return reply;
}

async function watchBots(): Promise<void> {
  openRecording(await withSeed(fightBattle));
  await refreshSaves();
}

async function begin(): Promise<void> {
  const games = await listGames();
  const unfinished = games.find(({ over, playable }) => playable && !over);
  await openGame(
    unfinished === undefined ? await withSeed(startGame) : await loadGame(unfinished.game),
  );
}

/**
 * Four cases. Without a seed, the battle on screen starts again: a game as a new game on the
 * server, and a recording by playing it from its beginning. With a seed, there is a new battle: a
 * game if the person plays or played the one on screen, and otherwise one between two bots.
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

/**
 * Two buttons send this form. `submitter` is the one that was clicked. `preventDefault` stops what
 * a browser does with a form on its own, which is to load the page again.
 */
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
  /*
   * A box that was just clicked still has the keyboard, and Space would tick it again instead of
   * controlling the battle.
   */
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
/**
 * The rows of the log are made anew all the time, so the list listens for all of them. A click on
 * something inside it arrives here too, and `closest` goes up from there to the button around it.
 */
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
  /*
   * With Caps Lock on, `key` is "G" and not "g". Names such as "ArrowLeft" have to stay as they
   * are.
   */
  KEYS.get(event.key.length === 1 ? event.key.toLowerCase() : event.key)?.();
});

void attempt(begin);
