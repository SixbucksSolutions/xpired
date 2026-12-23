/** The battle on screen, and what the person is doing with it. */

import { showEnd, showNote, showOrders } from "./bar.ts";
import { BlastPreview } from "./blast.ts";
import type { SimpleOrder } from "./command.ts";
import { nextUnit, orderAt, sameTile, simpleOrder, throwAt } from "./command.ts";
import type { Perspective } from "./draw.ts";
import { canSee, draw, pointUnder, prepareCanvas } from "./draw.ts";
import { gameRecording, giveOrder, listGames, previewThrow } from "./engine.ts";
import type { Blast, Order, PlayerUpdate, Position, UnitChoices } from "./events.ts";
import { attempt, chosenPerspective, page, say } from "./page.ts";
import { listFloors, showLog, showSaves, showSquad } from "./panels.ts";
import { Playback } from "./playback.ts";
import type { Recording } from "./recording.ts";
import { parseRecording, recordingOf } from "./recording.ts";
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
  /** The game's number if a person is or was playing. */
  readonly game: number | null;
  /** What the person can do, or null when there is nothing to decide. */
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

/** Return what the person can do right now, or nothing while events play out. */
function choices(): readonly UnitChoices[] {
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

/** Return whom to follow from floor to floor: who is selected, or who acts and can be seen. */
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

/** Keep the selected unit while it can act, and move on to the next one when it cannot. */
function selectReady(update: PlayerUpdate): void {
  const kept = update.choices.find(({ unit }) => unit === selected);
  if (kept === undefined || kept.actions === 0) {
    selected = nextUnit(update.choices, selected) ?? update.choices[0]?.unit ?? null;
  }
}

function open(recording: Recording, game: number | null, update: PlayerUpdate | null): void {
  const { map, seed } = recording.setup;
  // What a grenade would do in the battle that was on screen means nothing in this one.
  preview.aim(null);
  shown = {
    recording,
    log: writeLog(recording),
    context: prepareCanvas(page.canvas, map),
    game,
    update,
  };
  listFloors(page.level, map);
  page.heading.textContent = `${map.name}, seed ${seed}`;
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
  const recording = recordingOf(update.events);
  open(recording, update.game, update);
  selected = null;
  selectReady(update);
  const moments = findMoments(recording);
  playback.load(moments, moments.length - 1);
  await refreshSaves();
}

/** Show a finished game in full, including everything the soldiers never saw. */
async function review(game: number): Promise<void> {
  const recording = parseRecording(await gameRecording(game));
  page.fog.checked = true;
  page.side.value = "soldiers";
  open(recording, game, null);
  const moments = findMoments(recording);
  playback.load(moments, moments.length - 1);
  await refreshSaves();
}

/** Give an order, or do nothing without one. */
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
      const longer = recordingOf([...recording.events, ...next.events]);
      const moments = findMoments(longer);
      open(longer, game, next);
      selectReady(next);
      waiting = false;
      // Start with what is new, because everything before it has been shown.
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

/** Give the selected soldier an order that needs no target, if it is allowed. */
export function giveSimple(type: SimpleOrder): void {
  const picked = selection();
  give(picked && simpleOrder(picked, type));
}

/** Return the seed on screen and whether a person played it, or null before the first battle. */
export function current(): { readonly seed: number; readonly played: boolean } | null {
  return shown && { played: shown.game !== null, seed: shown.recording.setup.seed };
}
