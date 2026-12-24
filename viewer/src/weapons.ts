import type { Weapon } from "./events.ts";

export interface Trace {
  readonly spread: readonly number[];
  readonly width: number;
  readonly dash: readonly number[];
}

const PLAIN: Trace = { dash: [], spread: [0], width: 2 };

export function describeWeapon({ actions, far, reach, tears }: Weapon): string {
  if (tears) {
    return "tears down cover, even with a miss";
  }
  if (reach > 0 && actions > 1) {
    return `hits whatever the squad can see, but needs ${actions} actions`;
  }
  return far > 0 ? "deadly up close, weak from far away" : "good at any range";
}

export function traceOf(weapon: Weapon | undefined): Trace {
  if (weapon === undefined) {
    return PLAIN;
  }
  if (weapon.tears) {
    return { dash: [10, 6], spread: [-0.12, 0.12], width: 4 };
  }
  if (weapon.far > 0) {
    return { dash: [], spread: [-0.4, -0.2, 0, 0.2, 0.4], width: 1.5 };
  }
  return weapon.reach > 0 ? { dash: [], spread: [0], width: 4 } : PLAIN;
}
