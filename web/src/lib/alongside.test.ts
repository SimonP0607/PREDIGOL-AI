/// <reference types="bun" />
/** The shorter of two columns goes along with the page (UX-598): a column tells its own height, and stops telling it when it leaves. */
import { afterEach, describe, expect, test } from "bun:test";
import { restingTop, tellsItsHeight } from "./alongside";

const real = globalThis.ResizeObserver;
afterEach(() => {
  globalThis.ResizeObserver = real;
});

function column(offsetHeight: number) {
  const said = new Map<string, string>();
  const style = { setProperty: (name: string, value: string) => said.set(name, value) };
  const setAttribute = style.setProperty;
  return { el: { offsetHeight, style, setAttribute } as unknown as HTMLElement, said };
}

describe("a column's height", () => {
  test("is told at once, again when it changes, and no more once the column is gone", () => {
    let changed = () => {};
    const watched: unknown[] = [];
    let stopped = 0;
    globalThis.ResizeObserver = class {
      constructor(told: () => void) {
        changed = told;
      }
      observe(el: unknown) {
        watched.push(el);
      }
      unobserve() {}
      disconnect() {
        stopped += 1;
      }
    } as unknown as typeof ResizeObserver;
    const { el, said } = column(1200.4);
    const leave = tellsItsHeight(el);
    expect(watched).toEqual([el]);
    expect(said.get("data-alongside")).toBe("");
    expect(said.get("--column-h")).toBe("1201px");
    Object.assign(el, { offsetHeight: 300 });
    changed();
    expect(said.get("--column-h")).toBe("300px");
    leave?.();
    expect(stopped).toBe(1);
  });

  test("without a browser that can watch it, the column stands where it is", () => {
    Reflect.deleteProperty(globalThis, "ResizeObserver");
    const { el, said } = column(500);
    expect(tellsItsHeight(el)).toBeUndefined();
    expect(tellsItsHeight(null)).toBeUndefined();
    expect(said.size).toBe(0);
  });
});

describe("where a jump has to go", () => {
  const at = (top: number, height = 10) => ({ getBoundingClientRect: () => ({ top, height }) });
  const inside = (column: object | null) =>
    ({ ...at(-60), closest: () => column }) as unknown as Element;

  test("to where the thing rests, and not to where its column has it now", () => {
    // the grid starts 1,900 px over the window; the column, pinned, only 124: its first link is 64 under the column's top
    expect(restingTop(inside({ ...at(-124, 1100), parentElement: at(-1900) }))).toBe(-1836);
  });

  test("out of a column, or on a phone, where a column has no box, what is on the screen", () => {
    expect(restingTop(inside(null))).toBe(-60);
    expect(restingTop(inside({ ...at(0, 0), parentElement: at(-1900) }))).toBe(-60);
  });
});
