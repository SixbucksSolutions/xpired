import type { SimpleOrder } from "./command.ts";
import { heldDoors, sideOf, simpleOrder } from "./command.ts";
import type { BattleEnded, Order, UnitChoices } from "./events.ts";
import type { BattleState, Obstacle } from "./state.ts";
import { known } from "./state.ts";
import { describeWeapon } from "./weapons.ts";
import { describeCover, describeEnd } from "./words.ts";

/** What the bar needs to know about the person's turn. */
export interface Turn {
  readonly state: BattleState;
  readonly choices: UnitChoices;
  readonly throwing: boolean;
  /** Whether any unit can still act. */
  readonly unfinished: boolean;
}

export interface Controls {
  readonly give: (order: Order) => void;
  readonly toggleThrow: () => void;
}

function button(text: string, detail: string, action: (() => void) | null): HTMLButtonElement {
  const element = document.createElement("button");
  element.type = "button";
  element.textContent = text;
  element.disabled = action === null;
  if (detail !== "") {
    const small = document.createElement("small");
    small.textContent = detail;
    element.append(small);
  }
  if (action !== null) {
    element.addEventListener("click", action);
  }
  return element;
}

function count(amount: number, one: string): string {
  return `${amount} ${one}${amount === 1 ? "" : "s"}`;
}

/** Show a line of text in place of the orders, with an optional button. */
export function showNote(bar: HTMLElement, text: string, action?: [string, () => void]): void {
  const note = document.createElement("p");
  note.textContent = text;
  bar.replaceChildren(note, ...(action === undefined ? [] : [button(action[0], "", action[1])]));
}

/** Say how a battle that a person played ended. */
export function showEnd(bar: HTMLElement, ending: BattleEnded): void {
  showNote(bar, `${describeEnd(ending)}. Turn off Fog of war to see what you missed.`);
}

/** Return what a button for an order without a target does, or null if it is not allowed. */
function simple(type: SimpleOrder, choices: UnitChoices, controls: Controls): (() => void) | null {
  const order = simpleOrder(choices, type);
  return (
    order &&
    ((): void => {
      controls.give(order);
    })
  );
}

/**
 * Show the selected unit and a button for each order except a move, which needs a click on the map.
 * What the unit cannot do now is disabled, and shots it does not have are left out.
 */
export function showOrders(bar: HTMLElement, turn: Turn, controls: Controls): void {
  const { state, choices, throwing, unfinished } = turn;
  const { unit, actions, ammo, grenades } = choices;
  const { setup } = known(state.units, unit);
  const { weapon } = setup;
  const status = document.createElement("p");
  status.textContent = `${setup.name}: ${count(actions, "action")}, ${count(ammo, "shot")} loaded, ${count(grenades.length, "grenade")}`;
  const about = document.createElement("small");
  const trait =
    actions < weapon.actions
      ? `needs ${weapon.actions} actions, so it cannot fire this turn`
      : describeWeapon(weapon);
  about.textContent = `${weapon.name}: ${trait}`;
  status.append(about);
  const shots = choices.shots.map((shot) =>
    button(
      `Shoot ${known(state.units, shot.target).setup.name}, ${shot.chance}%`,
      `${describeCover(state.rules, shot.cover)}, ${shot.critical}% critical`,
      () => {
        controls.give({ type: "shoot", unit, target: shot.target });
      },
    ),
  );
  const grenade = button(
    "Grenade (G)",
    "",
    choices.throws.length > 0 ? controls.toggleThrow : null,
  );
  grenade.setAttribute("aria-pressed", String(throwing));
  const { position } = known(state.units, unit);
  function doorButton(
    { data, isOpen }: Obstacle,
    key: string,
    note: string,
    action: (() => void) | null,
  ): HTMLButtonElement {
    const side = data.edge === null ? "" : sideOf(position, data.edge);
    return button(
      `${isOpen ? "Close" : "Open"} door${key}`,
      `${data.kind}, ${side}${note}`,
      action,
    );
  }
  const doors = choices.doors.map((door, index) =>
    // The key uses the first door.
    doorButton(known(state.obstacles, door), index === 0 ? " (D)" : "", "", () => {
      controls.give({ type: "use_door", unit, door });
    }),
  );
  // Without actions no door can be used, so there is nothing to explain.
  const held = choices.actions > 0 ? heldDoors(state, position, choices.doors) : [];
  const heldButtons = held.map((door) => doorButton(door, "", ", something is in its way", null));
  const end = button("End turn (E)", "", () => {
    controls.give({ type: "end_turn" });
  });
  end.classList.toggle("primary", !unfinished);
  bar.replaceChildren(
    status,
    ...shots,
    grenade,
    button("Overwatch (O)", "", simple("overwatch", choices, controls)),
    button("Reload (R)", "", simple("reload", choices, controls)),
    ...doors,
    ...heldButtons,
    end,
  );
}
