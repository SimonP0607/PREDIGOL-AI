// UX-372: a piece that does not arrive has a second chance before the page is reloaded.
import { describe, expect, test } from "bun:test";
import { reloadOnStaleChunks } from "./pwa";
import { askTwice, hasSecondChance, isReloading, noteReloading } from "./staleModule";

const missing = () =>
  new TypeError("Failed to fetch dynamically imported module: https://predigolai.com/assets/x.js");

describe("a piece of the app that does not arrive", () => {
  test("is asked for once more, a moment later", async () => {
    let asked = 0;
    const piece = askTwice(async () => {
      asked += 1;
      if (asked === 1) throw missing();
      return "here";
    }, 5);
    expect(hasSecondChance()).toBe(true);
    expect(await piece).toBe("here");
    expect([asked, hasSecondChance()]).toEqual([2, false]);
  });

  test("the second failure is the real one", async () => {
    let asked = 0;
    const chances: boolean[] = [];
    const piece = askTwice(async () => {
      asked += 1;
      chances.push(hasSecondChance());
      throw missing();
    }, 5);
    await expect(piece).rejects.toThrow("Failed to fetch");
    expect(asked).toBe(2);
    expect(chances).toEqual([true, false]); // the page reloads for the second, not for the first
  });

  test("while the page reloads the reader keeps what he sees, not the error page", async () => {
    let asked = 0;
    const piece = askTwice(async () => {
      asked += 1;
      if (asked === 1) throw missing();
      return undefined; // Vite's answer once the page has said it will reload
    }, 5);
    const first = await Promise.race([
      piece.then(() => "drawn"),
      new Promise((done) => setTimeout(() => done("still waiting"), 40)),
    ]);
    expect([asked, first]).toEqual([2, "still waiting"]);
  });

  test("without a connection it waits for it, and the page is never loaded again meanwhile (UX-644)", async () => {
    const scope = globalThis as { window?: unknown };
    const before = scope.window;
    const back: Array<() => void> = [];
    const navigator = { onLine: false };
    scope.window = {
      navigator,
      addEventListener: (name: string, fn: () => void) => name === "online" && back.push(fn),
    };
    try {
      let asked = 0;
      const piece = askTwice(async () => {
        asked += 1;
        if (!navigator.onLine) throw missing();
        return "here";
      }, 5);
      const first = await Promise.race([
        piece,
        new Promise((done) => setTimeout(() => done("still waiting"), 40)),
      ]);
      // asked for once: the second time would have been the one that loads the page again
      expect([asked, first, hasSecondChance()]).toEqual([1, "still waiting", false]);
      navigator.onLine = true;
      back.forEach((fn) => fn());
      expect(await piece).toBe("here");
      expect(asked).toBe(2);
    } finally {
      scope.window = before;
    }
  });

  test("a fault of the piece itself is told at once", async () => {
    let asked = 0;
    const piece = askTwice(async () => {
      asked += 1;
      throw new Error("a bug");
    }, 5);
    await expect(piece).rejects.toThrow("a bug");
    expect([asked, hasSecondChance()]).toEqual([1, false]);
  });

  test("the page does not reload while the piece has its second chance", async () => {
    const listeners: Array<(e: { preventDefault: () => void }) => void> = [];
    let reloads = 0;
    noteReloading(false);
    const scope = globalThis as { window?: unknown };
    const before = scope.window;
    scope.window = {
      dispatchEvent: () => true,
      addEventListener: (_: string, fn: (e: { preventDefault: () => void }) => void) =>
        listeners.push(fn),
      sessionStorage: { getItem: () => null, setItem: () => undefined },
      location: { reload: () => void (reloads += 1) },
    };
    try {
      reloadOnStaleChunks();
      const failed = () => listeners.forEach((fn) => fn({ preventDefault: () => undefined }));
      let asked = 0;
      const piece = askTwice(async () => {
        asked += 1;
        failed(); // Vite says so before the import is rejected
        throw missing();
      }, 5);
      expect([reloads, isReloading()]).toEqual([0, false]);
      await expect(piece).rejects.toThrow();
      expect([asked, reloads, isReloading()]).toEqual([2, 1, true]);
    } finally {
      scope.window = before;
      noteReloading(false);
    }
  });
});
