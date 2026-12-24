/**
 * A screen for tests, which run without a browser. It writes down everything that is drawn on it or
 * put into it, so a test can compare that.
 */

import type { MapData } from "../src/events.ts";

/**
 * Makes a drawing context that draws nothing. A `Proxy` is an object that calls our own functions
 * whenever somebody reads or sets a field of it, whatever its name is. So `context.lineWidth = 2`
 * adds the text "lineWidth = 2" to `drawn`, and `context.fill()` adds "fill([])". Nobody has to
 * list all that a real context can do.
 */
export function paper(map: MapData): {
  readonly context: CanvasRenderingContext2D;
  readonly drawn: readonly string[];
} {
  const drawn: string[] = [];
  const known: Record<string, unknown> = {
    canvas: { width: map.width * 30 },
    // How many real pixels a map pixel takes. A browser calls this `a`, so we have to as well.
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
  /*
   * `as unknown as` makes the compiler believe that this is a real context. The drawing code reads
   * only what is in `known`. Everything else that it calls or sets is written down.
   */
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion
  return { context: context as unknown as CanvasRenderingContext2D, drawn };
}

/**
 * Stands in for an element of the page, such as a button or a list, with only what our code uses.
 */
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
 * Returns the same part twice: as what our code takes, and as what a test can look into. From then
 * on, `document.createElement` makes parts too.
 */
export function emptyPart(): { readonly part: Part; readonly element: HTMLElement } {
  Object.assign(globalThis, { document: { createElement: (): Part => new Part() } });
  const part = new Part();
  // `Part` has everything that our code uses of an element.
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion
  return { element: part as unknown as HTMLElement, part };
}
