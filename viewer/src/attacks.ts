import type { GrenadeExploded, ShotFired } from "./events.ts";
import { COLORS, FULL_CIRCLE, TILE, center, drawLabel, fillTile } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";
import { traceOf } from "./weapons.ts";

const LABELS = { cover: "Cover", critical: "Critical", hit: "Hit", miss: "Miss" } as const;

/** How many tiles beyond the target a shot ends, so a miss flies on and cover stops it short. */
const PAST_TARGET = { cover: -0.5, critical: 0, hit: 0, miss: 1.8 } as const;

function isHit({ result }: ShotFired): boolean {
  return result === "hit" || result === "critical";
}

function drawShot(context: CanvasRenderingContext2D, state: BattleState, shot: ShotFired): void {
  const target = known(state.units, shot.target).position;
  const [startX, startY] = center(shot.start);
  const [endX, endY] = center(shot.end);
  const length = Math.max(1, Math.hypot(endX - startX, endY - startY));
  const alongX = (endX - startX) / length;
  const alongY = (endY - startY) / length;
  const past = TILE * PAST_TARGET[shot.result];
  const shooter = state.units.get(shot.unit);
  const { dash, spread, width } = traceOf(shooter?.setup.weapon);

  context.strokeStyle = isHit(shot) ? COLORS.danger : COLORS.text;
  context.lineWidth = shot.result === "critical" ? width + 2 : width;
  context.lineJoin = "round";
  context.setLineDash(dash);
  for (const offset of spread) {
    const aside = TILE * (offset + (shot.result === "miss" ? 0.45 : 0));
    context.beginPath();
    // A unit that leaned out fires from the tile beside it, so join the two.
    context.moveTo(...center(shooter?.position ?? shot.start));
    context.lineTo(startX, startY);
    context.lineTo(endX + alongX * past - alongY * aside, endY + alongY * past + alongX * aside);
    if (isHit(shot) && offset === 0) {
      context.lineTo(...center(target));
    }
    context.stroke();
  }
  context.setLineDash([]);
  context.fillStyle = "#fff2c2";
  context.beginPath();
  context.arc(startX + alongX * 14, startY + alongY * 14, 5, 0, FULL_CIRCLE);
  context.fill();
  const text = `${shot.chance}% ${LABELS[shot.result]}`;
  drawLabel(context, text, target, isHit(shot) ? COLORS.danger : COLORS.text);
}

/** Light up every tile of a floor where an explosion hurts people, and its middle even more. */
function drawExplosion(
  context: CanvasRenderingContext2D,
  { at, tiles }: GrenadeExploded,
  level: number,
): void {
  for (const tile of tiles.filter((each) => each[2] === level)) {
    fillTile(context, tile, COLORS.danger, 0.55);
  }
  context.fillStyle = "#fff2c2";
  context.globalAlpha = at[2] === level ? 0.9 : 0.4;
  context.beginPath();
  context.arc(...center(at), TILE * 0.4, 0, FULL_CIRCLE);
  context.fill();
  context.globalAlpha = 1;
}

/** Draw the attack that is still playing out. */
export function drawAttack(
  context: CanvasRenderingContext2D,
  state: BattleState,
  attack: GrenadeExploded | ShotFired,
  level: number,
): void {
  if (attack.type === "shot_fired") {
    drawShot(context, state, attack);
  } else {
    drawExplosion(context, attack, level);
  }
}
