import type { GrenadeExploded, Position, ShotFired } from "./events.ts";
import { COLORS, FULL_CIRCLE, TILE, center } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

const BLAST_RADIUS = 2.3;

const LABELS = { cover: "Cover", critical: "Critical", hit: "Hit", miss: "Miss" } as const;

/** How many tiles beyond the target a shot ends, so a miss flies on and cover stops it short. */
const PAST_TARGET = { cover: -0.5, critical: 0, hit: 0, miss: 1.8 } as const;

function isHit({ result }: ShotFired): boolean {
  return result === "hit" || result === "critical";
}

function drawShotLabel(context: CanvasRenderingContext2D, shot: ShotFired, target: Position): void {
  const text = `${shot.chance}% ${LABELS[shot.result]}`;
  const [x, y] = center(target);
  const mapWidth = context.canvas.width / context.getTransform().a;
  context.font = "600 14px Bahnschrift, system-ui, sans-serif";
  const half = context.measureText(text).width / 2 + 6;
  const labelX = Math.min(Math.max(x, half), mapWidth - half);
  const labelY = y < TILE * 1.5 ? y + TILE : y - TILE;
  context.fillStyle = "rgb(12 17 23 / 88%)";
  context.beginPath();
  context.roundRect(labelX - half, labelY - 11, half * 2, 22, 4);
  context.fill();
  context.fillStyle = isHit(shot) ? COLORS.danger : COLORS.text;
  context.fillText(text, labelX, labelY);
}

function drawShot(context: CanvasRenderingContext2D, state: BattleState, shot: ShotFired): void {
  const target = known(state.units, shot.target).position;
  const [startX, startY] = center(shot.start);
  const [endX, endY] = center(shot.end);
  const length = Math.max(1, Math.hypot(endX - startX, endY - startY));
  const alongX = (endX - startX) / length;
  const alongY = (endY - startY) / length;
  const past = TILE * PAST_TARGET[shot.result];
  const aside = shot.result === "miss" ? TILE * 0.45 : 0;

  context.strokeStyle = isHit(shot) ? COLORS.danger : COLORS.text;
  context.lineWidth = shot.result === "critical" ? 4 : 2;
  context.lineJoin = "round";
  context.beginPath();
  // A unit that leaned out fires from the tile beside it, so join the two.
  context.moveTo(...center(state.units.get(shot.unit)?.position ?? shot.start));
  context.lineTo(startX, startY);
  context.lineTo(endX + alongX * past - alongY * aside, endY + alongY * past + alongX * aside);
  if (isHit(shot)) {
    context.lineTo(...center(target));
  }
  context.stroke();
  context.fillStyle = "#fff2c2";
  context.beginPath();
  context.arc(startX + alongX * 14, startY + alongY * 14, 5, 0, FULL_CIRCLE);
  context.fill();
  drawShotLabel(context, shot, target);
}

function drawExplosion(context: CanvasRenderingContext2D, { at }: GrenadeExploded): void {
  const [x, y] = center(at);
  context.fillStyle = COLORS.danger;
  context.globalAlpha = 0.45;
  context.beginPath();
  context.arc(x, y, TILE * BLAST_RADIUS, 0, FULL_CIRCLE);
  context.fill();
  context.globalAlpha = 1;
}

/** Draw the attack that is still playing out. */
export function drawAttack(
  context: CanvasRenderingContext2D,
  state: BattleState,
  attack: GrenadeExploded | ShotFired,
): void {
  if (attack.type === "shot_fired") {
    drawShot(context, state, attack);
  } else {
    drawExplosion(context, attack);
  }
}
