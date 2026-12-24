/**
 * Paints the whole map anew for every picture. `draw` at the end decides the order, and what is
 * painted later covers what is there already. The top of `paint.ts` says how a canvas works.
 */

import { drawAttack } from "./attacks.ts";
import { drawWarnings } from "./collapse.ts";
import type { GrenadeExploded, MapData, ShotFired, Side } from "./events.ts";
import { drawStairs } from "./floors.ts";
import type { Plan } from "./overlay.ts";
import { drawAim, drawReach } from "./overlay.ts";
import { COLORS, FULL_CIRCLE, TILE, center } from "./paint.ts";
import type { BattleState, Unit } from "./state.ts";
import { otherSide } from "./state.ts";
import type { Point } from "./terrain.ts";
import { drawFog, drawLadders, drawObstacles, drawTiles } from "./terrain.ts";

/** Whose knowledge the picture shows. "everything" is only for battles that nobody is playing. */
export type Perspective = Side | "everything";

/** Everything that a picture depends on. */
export interface Scene {
  readonly map: MapData;
  readonly state: BattleState;
  readonly attack: GrenadeExploded | ShotFired | null;
  readonly perspective: Perspective;
  /**
   * The floor that the person looks at. Floors below it are painted darker, and those above are
   * left out.
   */
  readonly level: number;
  /**
   * What the selected soldier can do and where the person points, or null when nobody is choosing.
   */
  readonly plan: Plan | null;
  /** Whether to mark where the soldiers last saw each enemy. */
  readonly remember: boolean;
  /** Whether to color the ground by its height, as `contours.ts` does. */
  readonly heights: boolean;
}

/**
 * Makes the canvas large enough for a map. Three sizes meet here. Our drawing code counts in map
 * pixels, 30 for each tile. The canvas stores `scale` real pixels for each of them, both across and
 * down, so that lines stay sharp on a screen with very small pixels. The page then stretches the
 * finished picture to the room that `style.css` gives it.
 */
export function prepareCanvas(canvas: HTMLCanvasElement, map: MapData): CanvasRenderingContext2D {
  const scale = Math.max(2, globalThis.devicePixelRatio);
  canvas.width = map.width * TILE * scale;
  canvas.height = map.height * TILE * scale;
  canvas.style.aspectRatio = `${map.width} / ${map.height}`;
  const context = canvas.getContext("2d");
  if (context === null) {
    throw new Error("This browser cannot draw the map.");
  }
  // From now on, the context multiplies every position and width by `scale` on its own.
  context.setTransform(scale, 0, 0, scale, 0, 0);
  return context;
}

/**
 * Turns the place of the mouse into a place on the map, in tiles. The mouse is measured in pixels
 * of the window, and how large the map is there depends on the window. So this asks where the
 * canvas is now, works out how far across and down it the mouse is, from 0 to 1, and multiplies
 * that by the size of the map. In the middle of a map with 25 columns, X is 12.5, which is in the
 * column with the number 12.
 */
export function pointUnder(canvas: HTMLCanvasElement, map: MapData, event: MouseEvent): Point {
  const box = canvas.getBoundingClientRect();
  return [
    ((event.clientX - box.left) / box.width) * map.width,
    ((event.clientY - box.top) / box.height) * map.height,
  ];
}

/** A side always sees its own units, and everybody sees the dead. */
export function canSee(state: BattleState, perspective: Perspective, unit: Unit): boolean {
  return (
    perspective === "everything" ||
    unit.setup.side === perspective ||
    unit.hp === 0 ||
    state.sight[perspective].spotted.has(unit.setup.id)
  );
}

function drawDead(context: CanvasRenderingContext2D, unit: Unit, level: number): void {
  const [x, y] = center(unit.position);
  context.strokeStyle = COLORS[unit.setup.side];
  context.globalAlpha = unit.position[2] === level ? 0.55 : 0.25;
  context.lineWidth = 3;
  context.lineCap = "round";
  context.beginPath();
  context.moveTo(x - 7, y - 7);
  context.lineTo(x + 7, y + 7);
  context.moveTo(x + 7, y - 7);
  context.lineTo(x - 7, y + 7);
  context.stroke();
  context.globalAlpha = 1;
}

/**
 * Draws an arrowhead for each floor between a unit and the floor on screen. They point up when the
 * unit is higher.
 */
function drawFloorsAway(context: CanvasRenderingContext2D, unit: Unit, level: number): void {
  const away = unit.position[2] - level;
  const [x, y] = center(unit.position);
  const way = away > 0 ? -1 : 1;
  context.strokeStyle = COLORS.text;
  context.lineWidth = 2;
  context.lineCap = "round";
  context.lineJoin = "round";
  context.beginPath();
  for (let floor = 0; floor < Math.abs(away); floor += 1) {
    const tip = y + way * (4 + floor * 5);
    context.moveTo(x + 11, tip - way * 4);
    context.lineTo(x + 15, tip);
    context.lineTo(x + 19, tip - way * 4);
  }
  context.stroke();
}

function drawUnit(context: CanvasRenderingContext2D, scene: Scene, unit: Unit): void {
  const { state, perspective, level, plan } = scene;
  const { side, name, hp } = unit.setup;
  const [x, y] = center(unit.position);
  context.globalAlpha = unit.position[2] === level ? 1 : 0.5;

  if ((plan === null ? state.acting : plan.choices.unit) === unit.setup.id) {
    context.fillStyle = "rgb(255 255 255 / 22%)";
    context.beginPath();
    context.arc(x, y, TILE * 0.62, 0, FULL_CIRCLE);
    context.fill();
  }
  context.fillStyle = COLORS[side];
  context.beginPath();
  context.roundRect(x - 10, y - 11, 20, 20, side === "soldiers" ? 4 : 10);
  context.fill();
  // A dashed outline says that the enemy does not see this unit.
  if (perspective === "everything" && !canSee(state, otherSide(side), unit)) {
    context.strokeStyle = COLORS.text;
    context.lineWidth = 1.5;
    context.setLineDash([3, 3]);
    context.stroke();
    context.setLineDash([]);
  }

  context.fillStyle = COLORS.ink;
  context.font = "700 13px Bahnschrift, system-ui, sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(side === "soldiers" ? name.charAt(0) : name.slice(-1), x, y - 0.5);

  const width = 20 / hp;
  for (let point = 0; point < hp; point += 1) {
    context.fillStyle = point < unit.hp ? COLORS.text : "rgb(255 255 255 / 20%)";
    context.fillRect(x - 10 + point * width + 0.5, y + 11, width - 1, 3);
  }
  if (unit.overwatch) {
    context.strokeStyle = COLORS.ladder;
    context.lineWidth = 2;
    context.beginPath();
    context.arc(x, y - 1, TILE * 0.5, -Math.PI * 0.85, -Math.PI * 0.15);
    context.stroke();
  }
  context.globalAlpha = 1;
  drawFloorsAway(context, unit, level);
}

function drawLastSeen(context: CanvasRenderingContext2D, { state, level }: Scene): void {
  context.strokeStyle = COLORS.aliens;
  context.fillStyle = COLORS.aliens;
  context.lineWidth = 1.5;
  for (const position of state.sight.soldiers.lastSeen.values()) {
    const [x, y] = center(position);
    context.globalAlpha = position[2] === level ? 0.8 : 0.4;
    context.setLineDash([3, 3]);
    context.beginPath();
    context.arc(x, y, TILE * 0.36, 0, FULL_CIRCLE);
    context.stroke();
    context.fillText("?", x, y);
  }
  context.setLineDash([]);
  context.globalAlpha = 1;
}

export function draw(context: CanvasRenderingContext2D, scene: Scene): void {
  const { map, state, attack, perspective, plan, level } = scene;
  context.fillStyle = COLORS.ink;
  context.fillRect(0, 0, map.width * TILE, map.height * TILE);
  for (let floor = 0; floor <= level; floor += 1) {
    /*
     * A half transparent dark layer goes over everything below each new floor. So somebody on a
     * roof can still see the ground, only darker. There is a hole in the floor above stairs, so
     * those are painted again on top of the layer.
     */
    if (floor > 0) {
      context.fillStyle = "rgb(12 17 23 / 50%)";
      context.fillRect(0, 0, map.width * TILE, map.height * TILE);
      drawStairs(context, map, floor - 1);
    }
    drawTiles(context, scene, floor);
    if (plan !== null && floor === level) {
      drawReach(context, plan, level);
    }
    drawObstacles(context, scene, floor);
    drawFog(context, scene, floor);
    drawWarnings(context, scene, floor);
  }
  drawLadders(context, scene);
  const shown = [...state.units.values()].filter((unit) => canSee(state, perspective, unit));
  for (const unit of shown.filter(({ hp }) => hp === 0)) {
    drawDead(context, unit, level);
  }
  const living = shown.filter(({ hp }) => hp > 0);
  // People on other floors come first, so that whoever is on this floor covers them.
  const elsewhere = living.filter(({ position }) => position[2] !== level);
  for (const unit of [...elsewhere, ...living.filter((other) => !elsewhere.includes(other))]) {
    drawUnit(context, scene, unit);
  }
  if (scene.remember) {
    drawLastSeen(context, scene);
  }
  if (attack !== null) {
    drawAttack(context, state, attack, level);
  }
  if (plan !== null) {
    drawAim(context, state, plan, level);
  }
}
