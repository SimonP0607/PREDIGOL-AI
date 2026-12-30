/// <reference types="bun" />
/** The reader's charts drawn by hand (UX-573): the line, the round numbers, the names that fit and the frame. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  besidePoint,
  corner,
  decimalsIn,
  linePath,
  namesUnder,
  niceTicks,
  stretches,
  ticksAround,
  type Point,
} from "./geometry";
import { Plot, scaleOf } from "./Plot";

/** The points of a path and, of a curve, its two handles. */
const numbers = (d: string): number[] => (d.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number);

describe("a line", () => {
  const points: Point[] = [
    [0, 10],
    [10, 40],
    [20, 40],
    [30, 5],
  ];

  test("straight, through every point; nothing for none, a point for one", () => {
    expect(linePath(points)).toBe("M0,10L10,40L20,40L30,5");
    expect(linePath([])).toBe("");
    expect(linePath([[3, 4]], true)).toBe("M3,4");
    expect(linePath(points.slice(0, 2), true)).toBe("M0,10L10,40");
  });

  test("smooth, it goes through every point and never over the highest or under the lowest", () => {
    const d = linePath(points, true);
    expect(d.startsWith("M0,10C")).toBe(true);
    const all = numbers(d);
    const heights = all.filter((_, i) => i % 2 === 1);
    expect(Math.max(...heights)).toBeLessThanOrEqual(40);
    expect(Math.min(...heights)).toBeGreaterThanOrEqual(5);
    // between two equal ones it is flat: both handles at their height
    expect(d).toContain("C13.33,40,16.67,40,20,40");
    for (const [x, y] of points) expect(d).toContain(`${x},${y}`);
  });
});

describe("a line with gaps (UX-587)", () => {
  const a: Point = [0, 1];
  const b: Point = [10, 2];
  const c: Point = [30, 3];

  test("it stops where there is nothing and goes on after it", () => {
    expect(stretches([a, b, null, c])).toEqual([[a, b], [c]]);
    expect(stretches([null, a, null, null, b, c, null])).toEqual([[a], [b, c]]);
    expect(stretches([a, b, c])).toEqual([[a, b, c]]);
    expect(stretches([null, null])).toEqual([]);
    expect(stretches([])).toEqual([]);
  });
});

describe("the numbers of an axis", () => {
  test("round, with the zero, and they hold every value", () => {
    expect(niceTicks([0.4, 1.7, 3.2])).toEqual([0, 1, 2, 3, 4]);
    expect(niceTicks([-1.2, 2.6])).toEqual([-2, -1, 0, 1, 2, 3]);
    expect(niceTicks([-7.5])).toEqual([-8, -6, -4, -2, 0]);
    expect(niceTicks([12, 95])).toEqual([0, 20, 40, 60, 80, 100]);
    expect(niceTicks([4.11])).toEqual([0, 1, 2, 3, 4, 5]);
    expect(niceTicks([-2, 2.18])).toEqual([-2, -1, 0, 1, 2, 3]);
    expect(niceTicks([0])).toEqual([0, 0.2]);
    for (const values of [
      [0.03],
      [-0.2, 0.1],
      [4.99],
      [1234, -56],
      [0, 0],
      [-0.45, 4.45],
      [-13, 3.44],
    ]) {
      const ticks = niceTicks(values);
      expect(ticks).toContain(0);
      expect(ticks.length).toBeGreaterThan(1);
      expect(ticks.length).toBeLessThan(9);
      expect(ticks[0]!).toBeLessThanOrEqual(Math.min(0, ...values));
      expect(ticks.at(-1)!).toBeGreaterThanOrEqual(Math.max(0, ...values));
      // one decimal is enough to say each one, so no two are written alike
      expect(new Set(ticks.map((v) => v.toFixed(1))).size).toBe(ticks.length);
    }
  });

  test("close to what they hold, when the zero says nothing: an Elo, odds, a difference of thousandths (UX-587)", () => {
    expect(ticksAround([1432, 1588])).toEqual([1400, 1450, 1500, 1550, 1600]);
    expect(ticksAround([1.86, 2.04])).toEqual([1.85, 1.9, 1.95, 2, 2.05]);
    expect(ticksAround([-0.011, -0.006])).toEqual([-0.011, -0.01, -0.009, -0.008, -0.007, -0.006]);
    expect(ticksAround([0, 12.4, -3])).toEqual([-5, 0, 5, 10, 15]);
    for (const values of [[5], [0], [0.0004], [-3, -3], [1e6, 1.2e6], [0.2, 0.21, 0.35]]) {
      const ticks = ticksAround(values);
      expect(ticks.length).toBeGreaterThan(1);
      expect(ticks.length).toBeLessThan(9);
      expect(ticks[0]!).toBeLessThanOrEqual(Math.min(...values));
      expect(ticks.at(-1)!).toBeGreaterThanOrEqual(Math.max(...values));
      expect(new Set(ticks.map((v) => v.toFixed(decimalsIn(ticks)))).size).toBe(ticks.length);
    }
    expect(decimalsIn([1400, 1450])).toBe(0);
    expect(decimalsIn([1.85, 1.9])).toBe(2);
    expect(decimalsIn([-0.011, -0.01])).toBe(3);
  });

  test("of a long row of days, the ones that fit without touching, and today's always", () => {
    const days = Array.from({ length: 30 }, (_, i) => `${i + 1} dic`);
    const line = (i: number) => i / 29;
    for (const width of [60, 90, 131, 200, 300, 640, 1100]) {
      const shown = namesUnder(days, line, width);
      expect(shown.at(-1)).toEqual({ at: 1, label: "30 dic", anchor: "end" });
      const long = (label: string) => label.length * 6.6;
      const boxes = shown.map(({ at, label, anchor = "middle" }) => {
        const x = at * width;
        const from = x - { start: 0, middle: long(label) / 2, end: long(label) }[anchor];
        return [from, from + long(label)] as const;
      });
      for (const [i, [from, to]] of boxes.entries()) {
        expect(from).toBeGreaterThanOrEqual(-8);
        expect(to).toBeLessThanOrEqual(width + 8);
        if (i > 0) expect(from - boxes[i - 1]![1]).toBeGreaterThanOrEqual(16);
      }
    }
    expect(namesUnder(days, line, 1100).length).toBeGreaterThan(10);
  });

  test("a short name keeps its place at the ends; a long one sits inside", () => {
    const line = (i: number) => i / 2;
    expect(namesUnder(["1", "2", "10"], line, 300, 10)).toEqual([
      { at: 0, label: "1" },
      { at: 0.5, label: "2" },
      { at: 1, label: "10" },
    ]);
    expect(namesUnder(["22 dic", "23 dic", "24 dic"], line, 300)).toEqual([
      { at: 0, label: "22 dic", anchor: "start" },
      { at: 0.5, label: "23 dic" },
      { at: 1, label: "24 dic", anchor: "end" },
    ]);
    // the last bar of many is a hair from the end: its day does not stand out of the card
    const bar = (i: number) => (i + 0.5) / 20;
    const twenty = Array.from({ length: 20 }, (_, i) => `${i + 5} dic`);
    expect(namesUnder(twenty, bar, 240).at(-1)).toEqual({ at: 1, label: "24 dic", anchor: "end" });
    expect(namesUnder(["24 dic"], () => 0.5, 0)).toHaveLength(1);
    expect(namesUnder([], line, 300)).toEqual([]);
  });
});

test("the corners of a radar: the first up, the rest with the clock", () => {
  const at = (i: number, reach = 1) => corner(i, 4, [50, 50], 40, reach).map(Math.round);
  expect([at(0), at(1), at(2), at(3)]).toEqual([
    [50, 10],
    [90, 50],
    [50, 90],
    [10, 50],
  ]);
  expect(at(2, 0)).toEqual([50, 50]);
});

describe("the frame", () => {
  const y = { domain: [0, 10], ticks: [0, 10], format: String, width: 30 } as const;
  const margin = { top: 5, right: 10, bottom: 20, left: 0 };

  test("the scale: the left end and the right, the lowest number and the highest", () => {
    const s = scaleOf({ width: 200, height: 125 }, y, margin);
    expect([s.x(0), s.x(1), s.y(0), s.y(10), s.y(5)]).toEqual([30, 190, 105, 5, 55]);
    // a box too small, or a price that never moved, is no division by zero
    const none = scaleOf({ width: 0, height: 0 }, { ...y, domain: [3, 3] }, margin);
    expect([none.x(1), none.y(3)].every(Number.isFinite)).toBe(true);
  });

  const plot = (props: { label?: string; tip?: () => string }) =>
    renderToStaticMarkup(
      <Plot y={y} margin={margin} xTicks={() => []} spots={[0, 1]} {...props}>
        {() => null}
      </Plot>,
    );

  test("the keyboard stops on it only where it has something to say, and with its name", () => {
    const asked = plot({ label: "Goles por partido", tip: () => "3" });
    expect(asked).toContain('tabindex="0"');
    expect(asked).toContain('aria-label="Goles por partido"');
    expect(asked).not.toContain("aria-hidden");
    for (const quiet of [plot({}), plot({ tip: () => "3" })]) {
      expect(quiet).toContain('aria-hidden="true"');
      expect(quiet).not.toContain("tabindex");
    }
    // nothing is drawn until it knows its size
    expect(asked).not.toContain("<svg");
  });

  test("what it says of a point goes on the side with more room, and never out of the chart", () => {
    expect(besidePoint(40, 300, 120)).toBe(50);
    expect(besidePoint(280, 300, 120)).toBe(150);
    // a chart hardly wider than its words: against an edge, over the point if there is no other way
    expect(besidePoint(100, 170, 150)).toBe(0);
    expect(besidePoint(60, 170, 150)).toBe(20);
    expect(besidePoint(60, 170, 200)).toBe(0);
  });
});
