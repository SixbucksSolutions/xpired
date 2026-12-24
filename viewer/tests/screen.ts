/** A screen without a browser, which writes down everything that is drawn on it. */

import type { MapData } from "../src/events.ts";

/** Return a context for drawing, and the list of everything that is done with it. */
export function paper(map: MapData): {
  readonly context: CanvasRenderingContext2D;
  readonly drawn: readonly string[];
} {
  const drawn: string[] = [];
  const known: Record<string, unknown> = {
    canvas: { width: map.width * 30 },
    // How large the map is drawn, by the name that it has in a browser.
    // oxlint-disable-next-line id-length
    getTransform: (): object => ({ a: 1 }),
    measureText: (text: string): Pick<TextMetrics, "width"> => ({ width: text.length * 8 }),
  };
  const context = new Proxy(known, {
    get: (_target, name): unknown => {
      function write(...details: readonly unknown[]): void {
        drawn.push(`${String(name)}(${JSON.stringify(details)})`);
      }
      return known[String(name)] ?? write;
    },
    set: (_target, name, value): boolean => {
      drawn.push(`${String(name)} = ${String(value)}`);
      return true;
    },
  });
  // The drawing code reads nothing else of a context. Everything it calls or sets is written down.
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion
  return { context: context as unknown as CanvasRenderingContext2D, drawn };
}

/** The part of an element of a page that lists and buttons use. */
export class Part {
  readonly classes = new Set<string>();
  readonly classList = {
    toggle: (name: string, on: boolean): void => {
      if (on) {
        this.classes.add(name);
      } else {
        this.classes.delete(name);
      }
    },
  };
  readonly dataset: Record<string, string> = {};
  className = "";
  disabled = false;
  scrollHeight = 0;
  scrollTop = 0;
  textContent = "";
  type = "";
  parts: readonly Part[] = [];
  click = (): void => {
    throw new Error(`Nothing happens after a click on: ${this.text}`);
  };

  /** Everything there is to read in this part of the page. */
  get text(): string {
    return [this.textContent, ...this.parts.map(({ text }) => text)].join(" ").trim();
  }

  append(...parts: readonly Part[]): void {
    this.parts = [...this.parts, ...parts];
  }

  replaceChildren(...parts: readonly Part[]): void {
    this.parts = parts;
  }

  addEventListener(_type: "click", action: () => void): void {
    this.click = action;
  }

  setAttribute(name: string, value: string): void {
    this.dataset[name] = value;
  }
}

/**
 * Return an empty part of a page, as the test reads it and as the viewer fills it. From then on,
 * `document` creates such parts too.
 */
export function emptyPart(): { readonly part: Part; readonly element: HTMLElement } {
  Object.assign(globalThis, { document: { createElement: (): Part => new Part() } });
  const part = new Part();
  // The viewer uses nothing else of an element here.
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion
  return { element: part as unknown as HTMLElement, part };
}
