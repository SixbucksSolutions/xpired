/**
 * Shows what a grenade would do while a person aims it. Only the sim engine knows that, so the page
 * asks the server. The hard part is time: the mouse can cross many tiles in a second, and an answer
 * can arrive when the person already aims at another tile.
 */

import { sameTile } from "./command.ts";
import type { Blast, ThrowGrenade } from "./events.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

/**
 * How many milliseconds the mouse has to stay on a tile before the server is asked. Otherwise,
 * every tile on the way would be a question of its own.
 */
export const REST = 60;

function sameThrow(one: ThrowGrenade | null, other: ThrowGrenade | null): boolean {
  if (one === null || other === null) {
    return one === other;
  }
  return one.unit === other.unit && sameTile(one.at, other.at);
}

export class BlastPreview {
  #aimed: ThrowGrenade | null = null;
  #blast: Blast | null = null;
  #timer: ReturnType<typeof setTimeout> | undefined;
  /**
   * These two come from whoever makes the preview: how to ask, and what to call when the answer is
   * here.
   */
  readonly #ask: (order: ThrowGrenade) => Promise<Blast | null>;
  readonly #answered: () => void;

  constructor(ask: (order: ThrowGrenade) => Promise<Blast | null>, answered: () => void) {
    this.#ask = ask;
    this.#answered = answered;
  }

  /** Null until the answer is here, and while nobody aims. */
  get blast(): Blast | null {
    return this.#blast;
  }

  /**
   * This is called for every picture, often with the same throw as before. Then the wait goes on,
   * or the answer that is here already stays.
   */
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
    /*
     * While `await` waited, the person may have aimed elsewhere, and then this answer is dropped.
     * `===` asks whether it is the very same object. So somebody who aims elsewhere and back again
     * gets the answer to the new question, and not to this one.
     */
    if (this.#aimed === order) {
      this.#blast = blast;
      this.#answered();
    }
  }
}

export function friendsHurt(
  { units }: Blast,
  state: Pick<BattleState, "units">,
  thrower: number,
): readonly number[] {
  const { side } = known(state.units, thrower).setup;
  return units.filter((unit) => known(state.units, unit).setup.side === side);
}

const NAMES = new Intl.ListFormat("en", { type: "conjunction" });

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
