/** What a grenade would do, as the sim engine works it out while somebody aims one. */

import { sameTile } from "./command.ts";
import type { Blast, ThrowGrenade } from "./events.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

/** How long the pointer rests on a tile before the sim engine is asked, in milliseconds. */
export const REST = 60;

function sameThrow(one: ThrowGrenade | null, other: ThrowGrenade | null): boolean {
  if (one === null || other === null) {
    return one === other;
  }
  return one.unit === other.unit && sameTile(one.at, other.at);
}

/** Asks what the grenade that is being aimed would do, and forgets answers that come too late. */
export class BlastPreview {
  #aimed: ThrowGrenade | null = null;
  #blast: Blast | null = null;
  #timer: ReturnType<typeof setTimeout> | undefined;
  readonly #ask: (order: ThrowGrenade) => Promise<Blast | null>;
  readonly #answered: () => void;

  constructor(ask: (order: ThrowGrenade) => Promise<Blast | null>, answered: () => void) {
    this.#ask = ask;
    this.#answered = answered;
  }

  /** What the aimed grenade would do. Null without an answer, or when no grenade is aimed. */
  get blast(): Blast | null {
    return this.#blast;
  }

  /** Aim a grenade, or none. Aiming the same one again changes nothing. */
  aim(order: ThrowGrenade | null): void {
    if (sameThrow(order, this.#aimed)) {
      return;
    }
    clearTimeout(this.#timer);
    this.#aimed = order;
    this.#blast = null;
    if (order !== null) {
      this.#timer = setTimeout(() => {
        void this.#find(order);
      }, REST);
    }
  }

  async #find(order: ThrowGrenade): Promise<void> {
    const blast = await this.#ask(order);
    // Somebody may have aimed elsewhere and back again, so compare the order itself.
    if (this.#aimed === order) {
      this.#blast = blast;
      this.#answered();
    }
  }
}

/** Return the units of the thrower's own side that a grenade would hurt. */
export function friendsHurt(
  { units }: Blast,
  state: Pick<BattleState, "units">,
  thrower: number,
): readonly number[] {
  const { side } = known(state.units, thrower).setup;
  return units.filter((unit) => known(state.units, unit).setup.side === side);
}

const NAMES = new Intl.ListFormat("en", { type: "conjunction" });

/** Warn about friends that a grenade would hurt, or return null if it hurts none. */
export function describeFriends(
  blast: Blast,
  state: Pick<BattleState, "units">,
  thrower: number,
): string | null {
  const names = friendsHurt(blast, state, thrower).map(
    (unit) => known(state.units, unit).setup.name,
  );
  return names.length > 0 ? `Hurts your own ${NAMES.format(names)}!` : null;
}

/** Say how many tiles a grenade reaches on the floors that are not showing, or return null. */
export function describeElsewhere({ tiles }: Blast, level: number): string | null {
  const counts = [
    ["below", tiles.filter((tile) => tile[2] < level).length],
    ["above", tiles.filter((tile) => tile[2] > level).length],
  ] as const;
  const parts = counts
    .filter(([, count]) => count > 0)
    .map(([where, count]) => `${count} ${count === 1 ? "tile" : "tiles"} ${where}`);
  return parts.length > 0 ? `Also hits ${NAMES.format(parts)}` : null;
}
