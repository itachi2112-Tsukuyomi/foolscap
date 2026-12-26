import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { Autosaver, type SaveState } from "./autosaver";

class HttpError extends Error {
  constructor(readonly status: number) {
    super(`status ${status}`);
  }
}

function setup() {
  const states: SaveState[] = [];
  const save = vi.fn(async (_content: string, base: number) => ({ revision: base + 1 }));
  const saver = new Autosaver<string>({
    revision: 1,
    save,
    onState: (state) => states.push(state),
    delayMs: 100,
    retryMs: 1000,
  });
  return { saver, save, states };
}

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

test("a burst of typing becomes one save", async () => {
  const { saver, save, states } = setup();
  saver.change("a");
  saver.change("ab");
  saver.change("abc");
  await vi.advanceTimersByTimeAsync(100);
  expect(save.mock.calls).toEqual([["abc", 1]]);
  expect(states.at(-1)).toBe("saved");
});

test("edits made during a save go out next, based on the new revision", async () => {
  const { saver, save } = setup();
  let finishFirst = (_: { revision: number }) => {};
  save.mockImplementationOnce(() => new Promise((resolve) => (finishFirst = resolve)));
  saver.change("first");
  await vi.advanceTimersByTimeAsync(100);
  saver.change("second");
  await vi.advanceTimersByTimeAsync(500);
  expect(save).toHaveBeenCalledTimes(1); // never two at once
  finishFirst({ revision: 2 });
  await vi.advanceTimersByTimeAsync(0);
  expect(save.mock.calls).toEqual([
    ["first", 1],
    ["second", 2],
  ]);
});

test("a network failure keeps the edits and retries", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(0));
  saver.change("text");
  await vi.advanceTimersByTimeAsync(100);
  expect(saver.state).toBe("retrying");
  await vi.advanceTimersByTimeAsync(1000);
  expect(save).toHaveBeenLastCalledWith("text", 1);
  expect(saver.state).toBe("saved");
});

test("a conflict stops saving until the person decides", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(409));
  saver.change("mine");
  await vi.advanceTimersByTimeAsync(100);
  saver.change("mine, still typing");
  await vi.advanceTimersByTimeAsync(5000);
  await saver.flush();
  expect(saver.state).toBe("conflict");
  expect(save).toHaveBeenCalledTimes(1);

  saver.reset(7);
  saver.change("on top of theirs");
  await vi.advanceTimersByTimeAsync(100);
  expect(save).toHaveBeenLastCalledWith("on top of theirs", 7);
});

test("losing access stops saving", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(403));
  saver.change("text");
  await vi.advanceTimersByTimeAsync(5000);
  expect(saver.state).toBe("blocked");
  expect(save).toHaveBeenCalledTimes(1);
});

test("rejected content is tried again after the next edit", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(422));
  saver.change("too long");
  await vi.advanceTimersByTimeAsync(5000);
  expect(saver.state).toBe("rejected");
  expect(save).toHaveBeenCalledTimes(1);
  saver.change("short");
  await vi.advanceTimersByTimeAsync(100);
  expect(saver.state).toBe("saved");
});

test("a save whose answer was lost is repeated as it was before newer edits go out", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(0));
  saver.change("sent");
  await vi.advanceTimersByTimeAsync(100);
  saver.change("sent, and more");
  await vi.advanceTimersByTimeAsync(100);
  expect(save.mock.calls).toEqual([
    ["sent", 1],
    ["sent", 1],
    ["sent, and more", 2],
  ]);
  expect(saver.state).toBe("saved");
});

test("an ended session is reported, and saving resumes after signing in", async () => {
  const { saver, save } = setup();
  save.mockRejectedValueOnce(new HttpError(401));
  saver.change("text");
  await vi.advanceTimersByTimeAsync(100);
  expect(saver.state).toBe("signed-out");
  await vi.advanceTimersByTimeAsync(1000);
  expect(save).toHaveBeenLastCalledWith("text", 1);
  expect(saver.state).toBe("saved");
});
