/**
 * Plays a battle: shows a moment, waits, and shows the next one. `timeline.ts` says what a moment
 * is.
 *
 * This knows nothing about the page. It is told what to call after each change, and whom to ask for
 * the speed, so a test can run it without a browser.
 */

import type { Moment } from "./timeline.ts";

export class Playback {
  /**
   * A name that starts with `#` is private, and nothing outside the class can reach it. The `get`
   * functions below look like fields from outside: `playback.index`, without brackets.
   */
  #moments: readonly Moment[] = [];
  #index = 0;
  #playing = false;
  /**
   * `setTimeout` calls a function later and returns something to cancel it with. This is its type.
   */
  #timer: ReturnType<typeof setTimeout> | undefined;
  readonly #changed: () => void;
  readonly #speed: () => number;

  constructor(changed: () => void, speed: () => number) {
    this.#changed = changed;
    this.#speed = speed;
  }

  get index(): number {
    return this.#index;
  }

  get playing(): boolean {
    return this.#playing;
  }

  get last(): number {
    return Math.max(0, this.#moments.length - 1);
  }

  get atEnd(): boolean {
    return this.#index === this.last;
  }

  get count(): number {
    return this.#moments[this.#index]?.count ?? 0;
  }

  load(moments: readonly Moment[], index: number): void {
    this.#moments = moments;
    this.goTo(index);
  }

  goTo(index: number): void {
    this.#stop();
    this.#index = Math.min(Math.max(index, 0), this.last);
    this.#changed();
  }

  goToEvent(count: number): void {
    this.goTo(this.#moments.findIndex((moment) => moment.count >= count));
  }

  step(change: number): void {
    this.goTo(this.#index + change);
  }

  play(): void {
    if (this.atEnd) {
      this.#index = 0;
    }
    this.#playing = !this.atEnd;
    this.#changed();
    this.schedule();
  }

  toggle(): void {
    if (this.#playing) {
      this.goTo(this.#index);
    } else {
      this.play();
    }
  }

  /**
   * Cancels the wait that was going on, so there are never two at once. Whoever changes the speed
   * calls this too, and the current moment starts its wait again.
   */
  schedule(): void {
    clearTimeout(this.#timer);
    const moment = this.#moments[this.#index];
    if (this.#playing && moment !== undefined) {
      this.#timer = setTimeout(() => {
        this.#advance();
      }, moment.duration / this.#speed());
    }
  }

  #advance(): void {
    this.#index += 1;
    if (this.atEnd) {
      this.#stop();
    }
    this.#changed();
    this.schedule();
  }

  #stop(): void {
    this.#playing = false;
    clearTimeout(this.#timer);
  }
}
