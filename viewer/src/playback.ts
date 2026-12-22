import type { Moment } from "./timeline.ts";

/** Steps through the moments of a battle, on request or as time passes. */
export class Playback {
  #moments: readonly Moment[] = [];
  #index = 0;
  #playing = false;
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

  /** How many events have happened by now. */
  get count(): number {
    return this.#moments[this.#index]?.count ?? 0;
  }

  /** Take new moments and stop at one of them. */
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

  /** Wait for the current moment to pass, at the speed chosen now. */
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
