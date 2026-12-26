/**
 * Saves a document while someone types.
 *
 * Rules it keeps:
 * - Only one save is on its way at a time, so saves cannot arrive out of order.
 * - Edits made during a save go out in the next one; none are lost.
 * - When the network fails it keeps the edits and tries again. The save may have
 *   arrived with only its answer lost, so it first repeats exactly what it sent:
 *   the server recognises that, and it is not mistaken for someone else's change.
 * - When the session has ended it says so, and keeps trying until the person has
 *   signed in again.
 * - When someone else saved first, or access was removed, it stops, keeps the
 *   edits, and leaves the decision to the person.
 * - When the server rejects the content itself (too large, for example) it waits
 *   for the next edit, which may fix the problem.
 *
 * It knows nothing about React or the editor, so it can be tested on its own.
 */
export type SaveState =
  | "saved"
  | "unsaved"
  | "saving"
  | "retrying"
  | "signed-out"
  | "rejected"
  | "conflict"
  | "blocked";

export interface AutosaverOptions<T> {
  revision: number;
  save: (content: T, baseRevision: number) => Promise<{ revision: number }>;
  onState: (state: SaveState, message?: string) => void;
  delayMs?: number;
  retryMs?: number;
}

export class Autosaver<T> {
  private pending: { content: T } | null = null;
  private unconfirmed: { content: T } | null = null; // sent, but no answer came
  private timer: ReturnType<typeof setTimeout> | undefined;
  private running: Promise<void> | null = null;
  private current: SaveState = "saved";
  private _revision: number;

  constructor(private readonly options: AutosaverOptions<T>) {
    this._revision = options.revision;
  }

  get state(): SaveState {
    return this.current;
  }

  get revision(): number {
    return this._revision;
  }

  change(content: T): void {
    this.pending = { content };
    if (this.current === "conflict" || this.current === "blocked") return;
    if (!this.running) this.setState("unsaved");
    this.schedule(this.options.delayMs ?? 800);
  }

  /** Saves now instead of waiting for a pause in typing. */
  flush(): Promise<void> {
    clearTimeout(this.timer);
    if (this.current === "conflict" || this.current === "blocked") return Promise.resolve();
    this.running ??= this.run().finally(() => {
      this.running = null;
    });
    return this.running;
  }

  /** Call after the newest version from the server has replaced the local one. */
  reset(revision: number): void {
    clearTimeout(this.timer);
    this.pending = null;
    this.unconfirmed = null;
    this._revision = revision;
    this.setState("saved");
  }

  private schedule(delay: number): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.flush(), delay);
  }

  private async run(): Promise<void> {
    let sending;
    while ((sending = this.unconfirmed ?? this.pending)) {
      if (sending === this.pending) this.pending = null;
      this.unconfirmed = null;
      this.setState("saving");
      try {
        this._revision = (await this.options.save(sending.content, this._revision)).revision;
      } catch (error) {
        const status = (error as { status?: number }).status ?? 0;
        if (status === 0 || status >= 500) this.unconfirmed = sending;
        else if (status === 422 && this.pending) continue; // newer edits may be fine
        else this.pending ??= sending; // newer edits win over the ones that failed
        const message = error instanceof Error ? error.message : undefined;
        if (status === 409) this.setState("conflict", message);
        else if (status === 403 || status === 404) this.setState("blocked", message);
        else if (status === 422) this.setState("rejected", message);
        else {
          this.setState(status === 401 ? "signed-out" : "retrying", message);
          this.schedule(this.options.retryMs ?? 4000);
        }
        return;
      }
    }
    this.setState("saved");
  }

  private setState(state: SaveState, message?: string): void {
    this.current = state;
    this.options.onState(state, message);
  }
}
