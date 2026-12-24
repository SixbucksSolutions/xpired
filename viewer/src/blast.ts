import { sameTile } from "./command.ts";
import type { Blast, ThrowGrenade } from "./events.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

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
  readonly #ask: (order: ThrowGrenade) => Promise<Blast | null>;
  readonly #answered: () => void;

  constructor(ask: (order: ThrowGrenade) => Promise<Blast | null>, answered: () => void) {
    this.#ask = ask;
    this.#answered = answered;
  }

  get blast(): Blast | null {
    return this.#blast;
  }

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
