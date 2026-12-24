/**
 * Colors and sizes of everything on the map. What is missing here is drawn in a plain way, and
 * `tests/looks.test.ts` notices when that happens to something new.
 */

import { COLORS } from "./paint.ts";

/** The color for each letter of terrain. `src/xpired/drawing.py` says what the letters mean. */
export const GROUND: ReadonlyMap<string, string> = new Map([
  [".", COLORS.grass],
  ["_", COLORS.indoors],
  ["=", "#3b352b"],
  ["+", "#2c2f34"],
  ["#", "#3d4145"],
  [",", "#30371f"],
  [":", "#33474f"],
  [";", "#2b3530"],
  ["~", "#17405a"],
  ["o", "#45423e"],
  ["|", "#4d3f30"],
  ["-", "#463628"],
  ["'", "#5a5038"],
  ["*", "#5b6670"],
  ["m", "#392a1c"],
  ["%", "#8494a1"],
  ["^", COLORS.roof],
  ["A", "#5a3a35"],
  ["/", "#4a4238"],
]);

interface Look {
  readonly color: string;
  readonly round?: boolean;
  /** How much of the width of its tile it fills, from 0 to 1. */
  readonly size: number;
}

export const BLOCKS: ReadonlyMap<string, Look> = new Map<string, Look>([
  ["standing stone", { color: "#8a8f8c", size: 0.84 }],
  ["fuel pump", { color: "#d05a4a", size: 0.6 }],
  ["pipes", { color: "#8fa0a8", size: 0.8 }],
  ["campfire", { color: "#e08a3c", round: true, size: 0.5 }],
  ["conveyor", { color: "#6d7780", size: 0.86 }],
  ["stove", { color: "#aab2b8", size: 0.72 }],
  ["boiler", { color: "#9c7b6b", round: true, size: 0.92 }],
  ["snowdrift", { color: "#e8eef2", round: true, size: 0.8 }],
  ["jar", { color: "#a5684a", round: true, size: 0.56 }],
  ["stone lantern", { color: "#a7aba2", size: 0.5 }],
  ["snowmobile", { color: "#d9823b", size: 0.74 }],
  ["market stall", { color: "#c96a5a", size: 0.86 }],
  ["radio mast", { color: "#c4ccd2", size: 0.7 }],
  ["termite mound", { color: "#a8623f", round: true, size: 0.86 }],
  ["cactus", { color: "#5f9a5f", round: true, size: 0.7 }],
  ["bamboo", { color: "#8fb04f", round: true, size: 0.86 }],
  ["shrine", { color: "#c0483c", size: 0.84 }],
  ["scooter", { color: "#7fa8c9", size: 0.46 }],
  ["bus", { color: "#d8a63c", size: 0.98 }],
  ["scaffolding", { color: "#b7a27a", size: 0.8 }],
  ["altar", { color: "#b9b2a4", size: 0.7 }],
  ["barrel", { color: "#a8603a", round: true, size: 0.56 }],
  ["bed", { color: "#b7c0cf", size: 0.78 }],
  ["beehive", { color: "#d9b04a", size: 0.5 }],
  ["bench", { color: "#9a7748", size: 0.5 }],
  ["boulder", { color: "#77797c", round: true, size: 0.72 }],
  ["bush", { color: "#5f8f46", round: true, size: 0.6 }],
  ["car", { color: "#5b7fb0", size: 0.86 }],
  ["cart", { color: "#96744a", size: 0.66 }],
  ["climbing frame", { color: "#d0793b", size: 0.7 }],
  ["container", { color: "#b0562f", size: 1 }],
  ["counter", { color: "#b08d5c", size: 0.84 }],
  ["crate", { color: "#8d6b42", size: 0.92 }],
  ["dumpster", { color: "#3f7f6a", size: 0.8 }],
  ["bicycle rack", { color: "#9fb1bd", size: 0.5 }],
  ["boat", { color: "#c9d6dc", size: 0.84 }],
  ["flower bed", { color: "#c86f8d", size: 0.7 }],
  ["palm tree", { color: "#5aa05a", round: true, size: 0.88 }],
  ["planter", { color: "#7f9a5a", size: 0.76 }],
  ["fountain", { color: "#6fb0c9", round: true, size: 0.86 }],
  ["generator", { color: "#c2a03a", size: 0.78 }],
  ["gravestone", { color: "#9aa0a6", size: 0.46 }],
  ["hay bale", { color: "#c79b3e", size: 0.72 }],
  ["log", { color: "#7a5a3c", size: 0.56 }],
  ["machine", { color: "#7f8c99", size: 0.92 }],
  ["pallets", { color: "#a98553", size: 0.74 }],
  ["pew", { color: "#8a5f3b", size: 0.6 }],
  ["pillar", { color: "#cfc8ba", round: true, size: 0.88 }],
  ["rubble", { color: "#8b857a", size: 0.6 }],
  ["shelves", { color: "#8f7a66", size: 0.92 }],
  ["silo", { color: "#b4bcc4", round: true, size: 0.98 }],
  ["sofa", { color: "#8c5a78", size: 0.72 }],
  ["statue", { color: "#a9b3ad", size: 0.88 }],
  ["table", { color: "#a07a50", size: 0.66 }],
  ["tractor", { color: "#a8443a", size: 0.94 }],
  ["tree", { color: "#3f7a4c", round: true, size: 0.9 }],
  ["van", { color: "#d5d9de", size: 0.94 }],
  ["water tank", { color: "#4f8fa8", round: true, size: 0.74 }],
  ["well", { color: "#8d9499", round: true, size: 0.7 }],
  ["wood pile", { color: "#80603f", size: 0.72 }],
  ["wreck", { color: "#6e5148", size: 0.94 }],
]);
export const PLAIN_BLOCK: Look = { color: COLORS.low, size: 0.7 };

/**
 * Color and width, in map pixels, of what stands on an edge. Plain walls are missing on purpose:
 * `drawWall` has one look for high ones and one for low ones.
 */
export const WALLS: ReadonlyMap<string, readonly [color: string, width: number]> = new Map([
  ["berm", ["#77694c", 5]],
  ["fence", ["#9a7748", 2]],
  ["hedge", ["#5f8f46", 6]],
  ["railing", ["#8d9aa6", 2]],
  ["window", [COLORS.window, 3]],
  ["glass wall", ["#c9f1f7", 1.5]],
  ["paper wall", ["#e9dfc3", 3]],
  ["canvas", ["#a9b087", 4]],
  ["mud wall", ["#b98a5e", 5]],
  ["trellis", ["#7f9a5a", 2]],
  ["wooden wall", ["#b98d5a", 5]],
  ["wire fence", ["#aab7c0", 2]],
  ["rubble", ["#736a5a", 6]],
  ["iron bars", ["#8d9aa6", 4]],
  ["wooden door", ["#c8793a", 5]],
  ["steel door", ["#6f8fae", 5]],
  ["half-glass door", ["#b78fe0", 4]],
]);
