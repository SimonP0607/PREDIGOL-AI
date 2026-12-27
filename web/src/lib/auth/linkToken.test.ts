/// <reference types="bun" />
/**
 * Plan UX, A7: the token of a one-use link travels in the address's fragment, is read once by its page and leaves
 * the address at once, without a new entry in the history.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { forgetLinkFromAddress, readLinkToken, resetLinkToken } from "./linkToken";

const TOKEN = "Ab3_-".repeat(8) + "xyz"; // 43 characters of base64url, the shape the server makes

describe("a one-use link's token", () => {
  afterEach(resetLinkToken);

  test("comes from the fragment, in the shape the server makes, and nothing else", () => {
    expect(readLinkToken({ hash: `#t=${TOKEN}`, pathname: "/activate" })).toBe(TOKEN);
    resetLinkToken();
    expect(readLinkToken({ hash: `#x=1&t=${TOKEN}`, pathname: "/unlock" })).toBe(TOKEN);
    resetLinkToken();
    for (const hash of ["", "#t=short", `#t=${TOKEN}<b>`, `#token=${TOKEN}`, `#t=${TOKEN}%20`]) {
      expect(readLinkToken({ hash, pathname: "/activate" }), hash).toBeNull();
    }
  });

  test("is remembered for its own page once the address is clean, and not for another", () => {
    readLinkToken({ hash: `#t=${TOKEN}`, pathname: "/reset-password" });
    expect(readLinkToken({ hash: "", pathname: "/reset-password" })).toBe(TOKEN);
    expect(readLinkToken({ hash: "", pathname: "/activate" })).toBeNull();
  });

  test("is nothing while the page renders on the server", () => {
    expect(readLinkToken(undefined)).toBeNull();
  });

  /** A tab: its address, its history and who listens to it. */
  function tab(hash: string) {
    const calls: unknown[][] = [];
    const heard = new Set<() => void>();
    let reloads = 0;
    const win = {
      location: { hash, pathname: "/unlock", search: "?lang=en", reload: () => void reloads++ },
      history: {
        state: { k: 1 },
        replaceState: (...args: unknown[]) => {
          calls.push(args);
          win.location.hash = "";
        },
      },
      addEventListener: (_: string, fn: () => void) => void heard.add(fn),
      removeEventListener: (_: string, fn: () => void) => void heard.delete(fn),
    };
    return {
      win: win as unknown as Window,
      calls,
      /** The reader opens another address of the same page: only the fragment changes. */
      opens: (next: string) => {
        win.location.hash = next;
        for (const fn of [...heard]) fn();
      },
      reloads: () => reloads,
    };
  }

  test("leaves the address in place: the same entry of the history, without the fragment", () => {
    const one = tab(`#t=${TOKEN}`);
    forgetLinkFromAddress(one.win);
    expect(one.calls).toEqual([[{ k: 1 }, "", "/unlock?lang=en"]]);
    const none = tab("");
    forgetLinkFromAddress(none.win);
    expect(none.calls).toHaveLength(0);
  });

  test("another link opened in the same tab starts the page again; anything else after the «#» does not (UX-547)", () => {
    const t = tab(`#t=${TOKEN}`);
    const stop = forgetLinkFromAddress(t.win);
    expect(t.reloads(), "taking the first one out of the address is not another link").toBe(0);
    t.opens("#ayuda");
    t.opens("#t=corto");
    expect(t.reloads()).toBe(0);
    t.opens(`#t=${TOKEN}2`);
    expect(t.reloads()).toBe(1);
    stop();
    t.opens(`#t=${TOKEN}3`);
    expect(t.reloads(), "a page that is gone no longer listens").toBe(1);
  });
});
