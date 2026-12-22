import type { Perspective } from "./draw.ts";
import { canSee } from "./draw.ts";
import type { Side } from "./events.ts";
import type { BattleState, Unit } from "./state.ts";
import type { LogLine } from "./words.ts";

function unitStatus(unit: Unit, visible: boolean): string {
  if (unit.hp === 0) {
    return "Dead";
  }
  if (!visible) {
    return "Out of sight";
  }
  return unit.overwatch ? "On overwatch" : "";
}

export function showSquad(
  list: HTMLElement,
  state: BattleState,
  side: Side,
  perspective: Perspective,
): void {
  const rows = [...state.units.values()]
    .filter((unit) => unit.setup.side === side)
    .map((unit) => {
      const visible = canSee(state, perspective, unit);
      const row = document.createElement("li");
      row.classList.toggle("dead", unit.hp === 0);
      row.classList.toggle("acting", visible && state.acting === unit.setup.id);
      const name = document.createElement("span");
      name.textContent = unit.setup.name;
      const status = document.createElement("span");
      status.className = "status";
      status.textContent = unitStatus(unit, visible);
      const health = document.createElement("span");
      health.className = "health";
      health.textContent = visible ? `${unit.hp}/${unit.setup.hp}` : "?";
      row.append(name, status, health);
      return row;
    });
  list.replaceChildren(...rows);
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
