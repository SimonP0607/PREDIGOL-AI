/// <reference types="bun" />
/**
 * Where a page opens when its address names a place (UX-493): the tab of a match is written there and is no element of the page, so the
 * match opened as far down as the page the reader came from. The browser's part is in e2e/user.spec.ts.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { openAtTop } from "./openAtTop";

type Fn = (arg: never) => void;
const page = globalThis as unknown as { window?: unknown; document?: unknown };
const before = { window: page.window, document: page.document };
let scrolls: number[][] = [];
let places: string[] = [];

beforeEach(() => {
  scrolls = [];
  places = [];
  page.window = { scrollTo: (x: number, y: number) => scrolls.push([x, y]) };
  page.document = { getElementById: (id: string) => (places.includes(id) ? {} : null) };
});
afterEach(() => {
  page.window = before.window;
  page.document = before.document;
});

/** A router that only tells: `go` is one navigation, from what the history says to the page drawn. */
function router() {
  let onHistory: Fn = () => undefined;
  let onRendered: Fn = () => undefined;
  openAtTop({
    history: { subscribe: (fn: Fn) => ((onHistory = fn), () => undefined) },
    subscribe: (_: string, fn: Fn) => ((onRendered = fn), () => undefined),
  } as never);
  return (action: string, hash: string, pathChanged = true) => {
    onHistory({ action: { type: action } } as never);
    onRendered({ pathChanged, toLocation: { hash } } as never);
  };
}

describe("a page whose address names a place it does not have", () => {
  test("opens at its top: a match by one of its tabs", () => {
    router()("PUSH", "postmatch");
    expect(scrolls).toEqual([[0, 0]]);
  });

  test("the reader comes back to it: it stays where the router leaves it", () => {
    const go = router();
    for (const back of ["BACK", "FORWARD", "GO"]) go(back, "postmatch");
    expect(scrolls).toEqual([]);
    go("PUSH", "markets");
    expect(scrolls).toEqual([[0, 0]]);
  });

  test("the place is there: the router goes to it", () => {
    places = ["my-parlays"];
    router()("PUSH", "my-parlays");
    expect(scrolls).toEqual([]);
  });

  test("another tab of the same page, or no place at all: nothing to do", () => {
    const go = router();
    go("REPLACE", "stats", false);
    go("PUSH", "");
    expect(scrolls).toEqual([]);
  });
});
