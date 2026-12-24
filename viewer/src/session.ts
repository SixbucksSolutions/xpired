/**
 * What is on screen now, and what happens from a click to the next picture:
 *
 * 1. `clickMap` turns the click into a tile, and `orderAt` turns the tile into an order.
 * 2. `give` sends the order to the server. This page knows no rules, so it cannot tell what will
 *    happen. The answer has the new events, those of the aliens' turn included, and `choices`:
 *    everything that each soldier can do next.
 * 3. `findMoments` cuts the events into moments to pause at, and `playback` goes through them.
 * 4. At each moment, `playback` calls `changed`, and that calls `show`. It works out the battle
 *    from its first event up to this one, and paints the whole map anew.
 *
 * So the past is shown in the same way as the present, only with fewer events.
 */

import { showEnd, showNote, showOrders } from "./bar.ts";
import { BlastPreview } from "./blast.ts";
import type { SimpleOrder } from "./command.ts";
import { nextUnit, orderAt, readyUnit, sameTile, simpleOrder, throwAt } from "./command.ts";
import type { Perspective } from "./draw.ts";
import { canSee, draw, pointUnder, prepareCanvas } from "./draw.ts";
import { gameRecording, giveOrder, listGames, previewThrow } from "./engine.ts";
import type { Blast, Order, PlayerUpdate, Position, UnitChoices } from "./events.ts";
import { attempt, chosenPerspective, page, say } from "./page.ts";
import { listFloors, showLog, showSaves, showSquad } from "./panels.ts";
import { Playback } from "./playback.ts";
import type { Recording } from "./recording.ts";
import { parseRecording, recordingOfGame, titleOf } from "./recording.ts";
import type { BattleState } from "./state.ts";
import { stateAfter } from "./state.ts";
import type { Point } from "./terrain.ts";
import { describePlace } from "./terrain.ts";
import { currentAttack, findMoments, writeLog } from "./timeline.ts";
import type { LogLine } from "./words.ts";

interface Shown {
  readonly recording: Recording;
  readonly log: readonly LogLine[];
  readonly context: CanvasRenderingContext2D;
  /** The number of the game on the server, or null when two bots fought this battle. */
  readonly game: number | null;
  /** The last answer of the server. Null as soon as nobody plays, also after the end of a game. */
  readonly update: PlayerUpdate | null;
}

let shown: Shown | null = null;
let state: BattleState | null = null;
let selected: number | null = null;
let hover: Position | null = null;
let throwing = false;
let waiting = false;

export const playback = new Playback(changed, () => Number(page.speed.value));

const preview = new BlastPreview(async (order) => {
  const game = shown?.game ?? null;
  let blast: Blast | null = null;
  if (game !== null) {
    await attempt(async () => {
      blast = await previewThrow(game, order);
    });
  }
  return blast;
}, paint);

function perspective(): Perspective {
  return chosenPerspective(Boolean(shown?.update));
}

function choices(): readonly UnitChoices[] {
  // `update` is about the newest moment, so in an older one nobody can do anything.
  const ready = playback.atEnd && !playback.playing && !waiting;
  return ready ? (shown?.update?.choices ?? []) : [];
}

function selection(): UnitChoices | null {
  return choices().find(({ unit }) => unit === selected) ?? null;
}

function paint(): void {
  if (shown === null || state === null) {
    return;
  }
  const picked = selection();
  preview.aim(picked && hover && throwing ? throwAt(picked, hover) : null);
  draw(shown.context, {
    map: state.map,
    state,
    attack: picked === null ? currentAttack(shown.recording, playback.count) : null,
    perspective: perspective(),
    level: Number(page.level.value),
    plan: picked === null ? null : { blast: preview.blast, choices: picked, hover, throwing },
    heights: page.heights.checked,
    remember: shown.update !== null,
  });
}

function showBar(): void {
  const picked = selection();
  const ending = shown?.recording.events.at(-1);
  page.bar.hidden = shown?.game === null;
  if (state !== null && picked !== null) {
    const unfinished = choices().some(({ actions }) => actions > 0);
    showOrders(page.bar, { choices: picked, state, throwing, unfinished }, { give, toggleThrow });
  } else if (playback.atEnd && ending?.type === "battle_ended") {
    showEnd(page.bar, ending);
  } else if (playback.playing || waiting) {
    showNote(page.bar, "Space skips ahead");
  } else {
    showNote(page.bar, "Looking back", ["Return to now", skip]);
  }
}

export function show(): void {
  if (shown === null) {
    return;
  }
  state = stateAfter(shown.recording, playback.count);
  paint();
  const view = { choices: choices(), perspective: perspective(), selected };
  showSquad(page.soldiers, state, "soldiers", view);
  showSquad(page.aliens, state, "aliens", view);
  showLog(page.log, shown.log, playback.count, view.perspective);
  showBar();
  page.turn.textContent = `Turn ${state.turn}, ${view.choices.length > 0 ? "your move" : state.side}`;
  page.position.max = String(playback.last);
  page.position.value = String(playback.index);
  page.play.textContent = playback.playing ? "Pause" : "Play";
  page.fogChoice.hidden = shown.update !== null;
  page.seeAs.hidden = shown.update !== null || !page.fog.checked;
}

function followed(): Position | undefined {
  const unit = state?.units.get(selection()?.unit ?? state.acting ?? 0);
  return state && unit && canSee(state, perspective(), unit) ? unit.position : undefined;
}

function changed(): void {
  show();
  const position = followed();
  if (position !== undefined) {
    page.level.value = String(position[2]);
    paint();
  }
  const update = shown?.update;
  if (update?.over === true && playback.atEnd && !playback.playing) {
    void attempt(async () => {
      await review(update.game);
    });
  }
}

export function skip(): void {
  playback.goTo(playback.last);
}

export function select(unit: number): void {
  selected = unit;
  throwing = false;
  const position = state?.units.get(unit)?.position;
  if (position !== undefined) {
    page.level.value = String(position[2]);
  }
  show();
}

function open(recording: Recording, game: number | null, update: PlayerUpdate | null): void {
  const { map } = recording.setup;
  preview.aim(null);
  shown = {
    recording,
    log: writeLog(recording),
    context: prepareCanvas(page.canvas, map),
    game,
    update,
  };
  listFloors(page.level, map);
  page.heading.textContent = titleOf(recording);
  say("");
}

export function openRecording(text: string): void {
  const recording = parseRecording(text);
  open(recording, null, null);
  playback.load(findMoments(recording), 0);
  playback.play();
}

export async function refreshSaves(): Promise<void> {
  showSaves(page.saves, await listGames(), shown?.game ?? null);
}

export async function openGame(update: PlayerUpdate): Promise<void> {
  const recording = recordingOfGame(update.events);
  open(recording, update.game, update);
  selected = readyUnit(update.choices, null);
  const moments = findMoments(recording);
  playback.load(moments, moments.length - 1);
  await refreshSaves();
}

async function review(game: number): Promise<void> {
  const recording = parseRecording(await gameRecording(game));
  page.fog.checked = true;
  page.side.value = "soldiers";
  open(recording, game, null);
  const moments = findMoments(recording);
  playback.load(moments, moments.length - 1);
  await refreshSaves();
}

export function give(order: Order | null): void {
  const update = shown?.update;
  if (order === null || shown === null || !update || choices().length === 0) {
    return;
  }
  const { game, recording } = shown;
  waiting = true;
  throwing = false;
  hover = null;
  void attempt(async () => {
    try {
      const next = await giveOrder(update.game, order);
      const longer = recordingOfGame([...recording.events, ...next.events]);
      const moments = findMoments(longer);
      open(longer, game, next);
      selected = readyUnit(next.choices, selected);
      waiting = false;
      // Everything before this has been on screen already.
      const first = moments.findIndex(({ count }) => count > recording.events.length);
      playback.load(moments, first);
      playback.play();
    } finally {
      waiting = false;
      show();
    }
  });
}

export function toggleThrow(): void {
  throwing = !throwing && (selection()?.throws.length ?? 0) > 0;
  show();
}

function pointOnMap(event: MouseEvent): Point | null {
  return shown && pointUnder(page.canvas, shown.recording.setup.map, event);
}

function tileUnder(event: MouseEvent): Position | null {
  const point = pointOnMap(event);
  return point && [Math.floor(point[0]), Math.floor(point[1]), Number(page.level.value)];
}

export function clickMap(event: MouseEvent): void {
  const tile = tileUnder(event);
  const picked = selection();
  if (tile === null || state === null || picked === null) {
    return;
  }
  const { units } = state;
  const friend = choices().find(({ unit }) => {
    const position = units.get(unit)?.position;
    return position !== undefined && sameTile(position, tile);
  });
  if (friend !== undefined && !throwing) {
    select(friend.unit);
    return;
  }
  give(orderAt(picked, state, tile, throwing));
}

export function hoverOver(event: MouseEvent | null): void {
  const point = event === null ? null : pointOnMap(event);
  page.canvas.title =
    point && state ? describePlace(state.map, state, point, Number(page.level.value)) : "";
  const tile = event === null ? null : tileUnder(event);
  const same = tile !== null && hover !== null && sameTile(tile, hover);
  // `same` is false when one of them is null. `tile !== hover` is there for when both are.
  if (!same && tile !== hover) {
    hover = tile;
    paint();
  }
}

export function selectNext(): void {
  const next = nextUnit(choices(), selected);
  if (next !== null) {
    select(next);
  }
}

export function giveSimple(type: SimpleOrder): void {
  const picked = selection();
  give(picked && simpleOrder(picked, type));
}

export function currentGame(): number | null {
  return shown?.game ?? null;
}
