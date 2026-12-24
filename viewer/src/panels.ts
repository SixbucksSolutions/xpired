/**
 * Fills the lists beside the map: the squads, the saved games, the floors and the log. Each
 * function throws away what was in its list and builds it anew.
 */

import type { Perspective } from "./draw.ts";
import { canSee } from "./draw.ts";
import type { GameSummary, MapData, Side, UnitChoices } from "./events.ts";
import { floorNames } from "./floors.ts";
import type { BattleState, Unit } from "./state.ts";
import type { LogLine } from "./words.ts";

export interface SquadView {
  readonly perspective: Perspective;
  readonly choices: readonly UnitChoices[];
  readonly selected: number | null;
}

function unitStatus(unit: Unit, visible: boolean, choices: UnitChoices | undefined): string {
  if (unit.hp === 0) {
    return "Dead";
  }
  if (!visible) {
    return "Out of sight";
  }
  if (unit.overwatch) {
    return "On overwatch";
  }
  // A filled circle for each action that is left
  return choices === undefined ? "" : "\u25CF".repeat(choices.actions);
}

export function showSquad(
  list: HTMLElement,
  state: BattleState,
  side: Side,
  { perspective, choices, selected }: SquadView,
): void {
  // Whom to highlight: the selected soldier while the person chooses, and otherwise whoever acts
  const active = choices.length > 0 ? selected : state.acting;
  const rows = [...state.units.values()]
    .filter((unit) => unit.setup.side === side)
    .map((unit) => {
      const { id, name, hp, weapon } = unit.setup;
      const visible = canSee(state, perspective, unit);
      const mine = choices.find((choice) => choice.unit === id);
      const row = document.createElement("li");
      row.classList.toggle("dead", unit.hp === 0);
      row.classList.toggle("acting", visible && active === id);
      const title = document.createElement(mine === undefined ? "span" : "button");
      title.className = "name";
      title.textContent = name;
      title.dataset["unit"] = String(id);
      const gun = document.createElement("small");
      gun.textContent = weapon.name;
      const status = document.createElement("span");
      status.className = "status";
      status.textContent = unitStatus(unit, visible, mine);
      const health = document.createElement("span");
      health.className = "health";
      health.textContent = visible ? `${unit.hp}/${hp}` : "?";
      row.append(title, gun, status, health);
      return row;
    });
  if (rows.length === 0) {
    const row = document.createElement("li");
    row.className = "none";
    row.textContent = "None seen yet";
    rows.push(row);
  }
  list.replaceChildren(...rows);
}

function savedAt(time: string): string {
  const date = new Date(time);
  const hour = date.getHours();
  const minute = String(date.getMinutes()).padStart(2, "0");
  // The hours 0 and 12 both become 12, and 13 becomes 1.
  const clock = `${((hour + 11) % 12) + 1}:${minute}${hour < 12 ? "am" : "pm"}`;
  const today = date.toDateString() === new Date().toDateString();
  const day = date.toLocaleDateString("en-US", { day: "numeric", month: "short" });
  return today ? clock : `${day}, ${clock}`;
}

function describeSave(summary: GameSummary): string {
  const { game, turn, over, winner, playable, saved_at: time } = summary;
  if (!playable) {
    return `Game ${game}: made with older rules, ${savedAt(time)}`;
  }
  const result = winner === "soldiers" ? "won" : "lost";
  const ending = winner === null ? "nobody won" : result;
  return `Game ${game}: turn ${turn}, ${over ? ending : "unfinished"}, ${savedAt(time)}`;
}

export function showSaves(
  select: HTMLSelectElement,
  games: readonly GameSummary[],
  current: number | null,
): void {
  const others = games.filter(({ game }) => game !== current);
  const label = others.length === 0 ? "No other games" : "Choose a game";
  const options = others.map((summary) => {
    const option = new Option(describeSave(summary), String(summary.game));
    option.disabled = !summary.playable;
    return option;
  });
  select.replaceChildren(new Option(label, ""), ...options);
  select.disabled = others.length === 0;
}

export function listFloors(select: HTMLSelectElement, map: MapData): void {
  const names = floorNames(map);
  const level = Math.min(Number(select.value), names.length - 1);
  const options = names.map((name, floor) => new Option(name, String(floor)));
  // The highest floor stands at the top of the list.
  select.replaceChildren(...options.toReversed());
  select.value = String(level);
}

export function changeFloor(select: HTMLSelectElement, change: number): void {
  const level = Number(select.value) + change;
  if (level >= 0 && level < select.options.length) {
    select.value = String(level);
  }
}

export function showLog(
  list: HTMLElement,
  log: readonly LogLine[],
  count: number,
  perspective: Perspective,
): void {
  const lines = log.filter(
    (line) =>
      line.count <= count && (perspective === "everything" || line.knownTo.includes(perspective)),
  );
  const rows = lines.map((line) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset["count"] = String(line.count);
    button.textContent = line.unseen?.side === perspective ? line.unseen.text : line.text;
    if (line.detail !== "") {
      const detail = document.createElement("small");
      detail.textContent = line.detail;
      button.append(detail);
    }
    const row = document.createElement("li");
    row.className = line.tone;
    row.append(button);
    return row;
  });
  list.replaceChildren(...rows);
  list.scrollTop = list.scrollHeight;
}
