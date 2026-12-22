import { drawAttack } from "./attacks.ts";
import type { GrenadeExploded, MapData, Position, ShotFired, Side } from "./events.ts";
import type { Plan } from "./overlay.ts";
import { drawAim, drawReach } from "./overlay.ts";
import { COLORS, FULL_CIRCLE, TILE, center } from "./paint.ts";
import type { BattleState, Obstacle, Unit } from "./state.ts";
import { otherSide } from "./state.ts";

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
}

const HIGH = 8;
const WEST_EDGE = 0;

const BLOCK_COLORS: ReadonlyMap<string, string> = new Map([
  ["hay bale", "#c79b3e"],
  ["tractor", "#a8443a"],
  ["tree", "#3f7a4c"],
]);

export function tileNumber(map: MapData, [x, y, level]: Position): number {
  return x + map.width * (y + map.height * level);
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

/** Say whether a side can see a unit. Its own units and the dead always count. */
export function canSee(state: BattleState, perspective: Perspective, unit: Unit): boolean {
  return (
    perspective === "everything" ||
    unit.setup.side === perspective ||
    unit.hp === 0 ||
    state.sight[perspective].spotted.has(unit.setup.id)
  );
}

function fillTile(
  context: CanvasRenderingContext2D,
  [x, y]: Position,
  color: string,
  strength = 1,
): void {
  context.globalAlpha = strength;
  context.fillStyle = color;
  context.fillRect(x * TILE, y * TILE, TILE, TILE);
  context.globalAlpha = 1;
}

/** Tint a tile for each side that can see it. */
function tintSight(context: CanvasRenderingContext2D, { map, state }: Scene, tile: Position): void {
  for (const side of ["soldiers", "aliens"] as const) {
    if (state.sight[side].tiles.has(tileNumber(map, tile))) {
      fillTile(context, tile, COLORS[side], 0.09);
    }
  }
}

function drawTiles(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, state, perspective } = scene;
  const upstairs = new Set(
    map.floors.filter((tile) => tile[2] > 0).map((tile) => tileNumber(map, tile)),
  );
  for (const tile of map.floors.filter((floor) => floor[2] === level)) {
    const [x, y, tileLevel] = tile;
    const everything = perspective === "everything";
    const seen = everything || state.sight[perspective].tiles.has(tileNumber(map, tile));
    const covered = upstairs.has(tileNumber(map, [x, y, tileLevel + 1]));
    const downstairs = covered ? COLORS.indoors : COLORS.grass;
    const color = tileLevel > 0 ? COLORS.roof : downstairs;
    fillTile(context, tile, seen ? color : COLORS.dark);
    if (everything) {
      tintSight(context, scene, tile);
    }
    context.strokeStyle = COLORS.grid;
    context.lineWidth = 1;
    context.strokeRect(x * TILE + 0.5, y * TILE + 0.5, TILE - 1, TILE - 1);
  }
}

function drawLadders(context: CanvasRenderingContext2D, { map, level }: Scene): void {
  context.strokeStyle = COLORS.ladder;
  context.lineWidth = 2;
  for (const link of map.links) {
    for (const end of [link.a, link.b]) {
      if (end[2] === level) {
        const [x, y] = center(end);
        context.beginPath();
        for (const rail of [-5, 5]) {
          context.moveTo(x + rail, y - 10);
          context.lineTo(x + rail, y + 10);
        }
        for (const rung of [-6, 0, 6]) {
          context.moveTo(x - 5, y + rung);
          context.lineTo(x + 5, y + rung);
        }
        context.stroke();
      }
    }
  }
}

function drawBlock(context: CanvasRenderingContext2D, { data }: Obstacle, tile: Position): void {
  const [x, y] = center(tile);
  context.fillStyle = BLOCK_COLORS.get(data.kind) ?? COLORS.low;
  context.beginPath();
  if (data.kind === "tree") {
    context.arc(x, y, TILE * 0.44, 0, FULL_CIRCLE);
  } else {
    const inset = data.height === HIGH ? 1 : 4;
    const size = TILE - inset * 2;
    context.roundRect(x - TILE / 2 + inset, y - TILE / 2 + inset, size, size, 3);
  }
  context.fill();
}

function drawWall(context: CanvasRenderingContext2D, { data }: Obstacle): void {
  const high = data.height === HIGH;
  const low = data.kind === "window" ? COLORS.window : COLORS.low;
  context.strokeStyle = high ? COLORS.wall : low;
  context.lineWidth = high ? 5 : 3;
  context.lineCap = high ? "square" : "butt";
  context.beginPath();
  for (const [x, y, , axis] of data.edges) {
    context.moveTo(x * TILE, y * TILE);
    if (axis === WEST_EDGE) {
      context.lineTo(x * TILE, (y + 1) * TILE);
    } else {
      context.lineTo((x + 1) * TILE, y * TILE);
    }
  }
  context.stroke();
}

function drawObstacles(context: CanvasRenderingContext2D, { state }: Scene, level: number): void {
  for (const obstacle of state.obstacles.values()) {
    if (obstacle.data.edges[0]?.[2] === level) {
      context.globalAlpha = 0.45 + (0.55 * obstacle.hp) / obstacle.data.hp;
      if (obstacle.data.tile === null) {
        drawWall(context, obstacle);
      } else {
        drawBlock(context, obstacle, obstacle.data.tile);
      }
    }
  }
  context.globalAlpha = 1;
}

function drawDead(context: CanvasRenderingContext2D, unit: Unit): void {
  const [x, y] = center(unit.position);
  context.strokeStyle = COLORS[unit.setup.side];
  context.globalAlpha = 0.55;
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

function drawUnit(context: CanvasRenderingContext2D, scene: Scene, unit: Unit): void {
  const { state, perspective, level, plan } = scene;
  const { side, name, hp } = unit.setup;
  const [x, y] = center(unit.position);
  context.globalAlpha = unit.position[2] === level ? 1 : 0.65;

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
}

/** Mark where each enemy was last seen, until somebody can see that the tile is empty. */
function drawLastSeen(context: CanvasRenderingContext2D, { map, state }: Scene): void {
  const { spotted, tiles } = state.sight.soldiers;
  context.strokeStyle = COLORS.aliens;
  context.fillStyle = COLORS.aliens;
  context.lineWidth = 1.5;
  context.globalAlpha = 0.6;
  for (const { setup, position, hp } of state.units.values()) {
    const lost = setup.side === "aliens" && hp > 0 && !spotted.has(setup.id);
    if (lost && !tiles.has(tileNumber(map, position))) {
      const [x, y] = center(position);
      context.setLineDash([3, 3]);
      context.beginPath();
      context.arc(x, y, TILE * 0.36, 0, FULL_CIRCLE);
      context.stroke();
      context.fillText("?", x, y);
    }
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
    }
    drawTiles(context, scene, floor);
    if (plan !== null && floor === level) {
      drawReach(context, plan, level);
    }
    drawObstacles(context, scene, floor);
  }
  drawLadders(context, scene);
  const shown = [...state.units.values()].filter((unit) => canSee(state, perspective, unit));
  for (const unit of shown.filter(({ hp }) => hp === 0)) {
    drawDead(context, unit);
  }
  for (const unit of shown.filter(({ hp }) => hp > 0)) {
    drawUnit(context, scene, unit);
  }
  if (scene.remember) {
    drawLastSeen(context, scene);
  }
  if (attack !== null) {
    drawAttack(context, state, attack);
  }
  if (plan !== null) {
    drawAim(context, state, plan);
  }
}
