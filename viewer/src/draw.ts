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

export type Perspective = Side | "everything";

export interface Scene {
  readonly map: MapData;
  readonly state: BattleState;
  readonly attack: GrenadeExploded | ShotFired | null;
  readonly perspective: Perspective;
  readonly level: number;
  /** What the person is about to do, or null when nobody is choosing. */
  readonly plan: Plan | null;
  /** Whether to mark where enemies were last seen. */
  readonly remember: boolean;
  /** Whether to color the ground by its height. */
  readonly heights: boolean;
}

/** Size a canvas for a map and return a context that draws in map pixels. */
export function prepareCanvas(canvas: HTMLCanvasElement, map: MapData): CanvasRenderingContext2D {
  const scale = Math.max(2, globalThis.devicePixelRatio);
  canvas.width = map.width * TILE * scale;
  canvas.height = map.height * TILE * scale;
  canvas.style.aspectRatio = `${map.width} / ${map.height}`;
  const context = canvas.getContext("2d");
  if (context === null) {
    throw new Error("This browser cannot draw the map.");
  }
  context.setTransform(scale, 0, 0, scale, 0, 0);
  return context;
}

/** Return where on a map the pointer is, in tiles. */
export function pointUnder(canvas: HTMLCanvasElement, map: MapData, event: MouseEvent): Point {
  const box = canvas.getBoundingClientRect();
  return [
    ((event.clientX - box.left) / box.width) * map.width,
    ((event.clientY - box.top) / box.height) * map.height,
  ];
}

/** Say whether a side can see a unit. Its own units and the dead always count. */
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

/** Mark a unit on another floor with an arrow for each floor that it is higher or lower. */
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

/** Mark where each enemy was last seen, until somebody can see that the tile is empty. */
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
    if (floor > 0) {
      // Dim the floors below, so that somebody on the roof can still see what to shoot at.
      context.fillStyle = "rgb(12 17 23 / 50%)";
      context.fillRect(0, 0, map.width * TILE, map.height * TILE);
      // The floor has a hole above these, so they stay bright.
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
  // Whoever is on the floor that is showing stands in front of people above and below.
  const living = shown.filter(({ hp }) => hp > 0);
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
