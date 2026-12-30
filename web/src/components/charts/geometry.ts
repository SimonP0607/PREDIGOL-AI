/**
 * The arithmetic of the charts (UX-573): where a line passes, where an axis puts its numbers and which day of a long row says its
 * name. Pure, so each piece is tested with numbers and not with a browser.
 */

export type Point = readonly [x: number, y: number];

const round = (v: number): number => Math.round(v * 100) / 100;

/** The slope at a point between its two neighbours that keeps a curve from passing over either (Fritsch and Carlson, as d3 draws it). */
function slope(a: Point, b: Point, c: Point): number {
  const [h0, h1] = [b[0] - a[0], c[0] - b[0]];
  const [s0, s1] = [h0 ? (b[1] - a[1]) / h0 : 0, h1 ? (c[1] - b[1]) / h1 : 0];
  if (s0 * s1 <= 0) return 0;
  const mean = (s0 * h1 + s1 * h0) / (h0 + h1);
  return Math.sign(s0) * 2 * Math.min(Math.abs(s0), Math.abs(s1), Math.abs(mean) / 2);
}

/** At an end, the slope that goes with the one beside it. */
function endSlope(a: Point, b: Point, beside: number): number {
  const h = b[0] - a[0];
  return h ? (3 * ((b[1] - a[1]) / h) - beside) / 2 : beside;
}

/**
 * A line through every point, for the `d` of a path. `smooth` rounds it without going over a point's neighbours: a mean of five matches never
 * looks higher than the highest one.
 */
export function linePath(points: readonly Point[], smooth = false): string {
  if (points.length === 0) return "";
  const start = `M${round(points[0]![0])},${round(points[0]![1])}`;
  if (!smooth || points.length < 3)
    return (
      start +
      points
        .slice(1)
        .map(([x, y]) => `L${round(x)},${round(y)}`)
        .join("")
    );
  const inner = points.slice(1, -1).map((p, i) => slope(points[i]!, p, points[i + 2]!));
  const last = points.length - 1;
  const slopes = [
    endSlope(points[0]!, points[1]!, inner[0]!),
    ...inner,
    endSlope(points[last - 1]!, points[last]!, inner.at(-1)!),
  ];
  return (
    start +
    points
      .slice(1)
      .map((b, i) => {
        const a = points[i]!;
        const third = (b[0] - a[0]) / 3;
        const [c1, c2] = [a[1] + third * slopes[i]!, b[1] - third * slopes[i + 1]!];
        return `C${round(a[0] + third)},${round(c1)},${round(b[0] - third)},${round(c2)},${round(b[0])},${round(b[1])}`;
      })
      .join("")
  );
}

/** The stretches of a line with no gap in them: it stops where there is nothing, and does not cross it as if there were. */
export function stretches(points: readonly (Point | null)[]): Point[][] {
  const out: Point[][] = [[]];
  for (const p of points) {
    if (p) out.at(-1)!.push(p);
    else if (out.at(-1)!.length) out.push([]);
  }
  return out.filter((s) => s.length > 0);
}

/** The round numbers that hold every value and the zero, about `about` of them: 1, 2 or 5 of its power of ten apart, never under a tenth. */
export function niceTicks(values: readonly number[], about = 5): number[] {
  const [low, high] = [Math.min(0, ...values), Math.max(0, ...values)];
  // one or two numbers more are better than half a chart with nothing in it
  const rough = Math.max((0.8 * (high - low || 1)) / (about - 1), 0.1);
  const power = 10 ** Math.floor(Math.log10(rough) + 1e-9);
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough - 1e-9)!;
  const [from, to] = [Math.floor(low / step + 1e-9), Math.ceil(high / step - 1e-9)];
  return Array.from({ length: Math.max(1, to - from) + 1 }, (_, i) =>
    Number(((from + i) * step).toFixed(6)),
  );
}

/** The round numbers that hold these values, as close to them as they are: an axis of Elo goes from 1,400 to 1,600, and not from zero. */
export function ticksAround(values: readonly number[], about = 5): number[] {
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const rough = (0.8 * (high - low || Math.abs(high) / 10 || 1)) / (about - 1);
  const power = 10 ** Math.floor(Math.log10(rough) + 1e-9);
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough * (1 - 1e-9))!;
  const from = Math.floor(low / step + 1e-9);
  const to = Math.max(from + 1, Math.ceil(high / step - 1e-9));
  return Array.from({ length: to - from + 1 }, (_, i) => Number(((from + i) * step).toFixed(9)));
}

/** The decimals that tell the numbers of an axis apart: none for whole ones. */
export function decimalsIn(ticks: readonly number[]): number {
  const longest = (v: number) => (/\.(\d+)/.exec(String(Number(v.toFixed(6))))?.[1] ?? "").length;
  return Math.max(0, ...ticks.map(longest));
}

/** What a letter of 12 px takes on the page, near enough to know whether two words touch. */
const LETTER = 6.6;

/** What a name may stand out of the ends of its axis: the margin a chart leaves beside it. */
const OVER = 8;

/** A name under a chart: where, from 0 (the left end) to 1, and how it sits there; in the middle, when it does not say. */
export interface XTick {
  at: number;
  label: string;
  anchor?: "start" | "middle" | "end";
}

/**
 * The names under a chart that fit in its width without touching: the last one always - it is today's - and, from it back, one in every so
 * many. One that would stand out of an end sits inside it.
 */
export function namesUnder(
  labels: readonly string[],
  at: (i: number) => number,
  width: number,
  gap = 16,
): XTick[] {
  const names = labels.map((label, i) => {
    const long = label.length * LETTER;
    const left = at(i) * width - long / 2;
    if (left + long > width + OVER)
      return { from: width - long, to: width, tick: { at: 1, label, anchor: "end" as const } };
    if (left < -OVER)
      return { from: 0, to: long, tick: { at: 0, label, anchor: "start" as const } };
    return { from: left, to: left + long, tick: { at: at(i), label } };
  });
  for (let every = 1; every <= names.length; every++) {
    const row = names.filter((_, i) => (names.length - 1 - i) % every === 0);
    if (row.every((n, i) => i === 0 || n.from - row[i - 1]!.to >= gap))
      return row.map((n) => n.tick);
  }
  return [];
}

/** Where the left edge of what a chart says of a point goes: beside it, on the side with more room, and never out of the chart. */
export function besidePoint(at: number, width: number, own: number, gap = 10): number {
  const left = at > width / 2 ? at - gap - own : at + gap;
  return Math.max(0, Math.min(left, width - own));
}

/** The corner of an axis of a radar: the first one up, the rest with the clock. `reach` from 0 (the centre) to 1 (the edge). */
export function corner(i: number, of: number, centre: Point, radius: number, reach: number): Point {
  const angle = (2 * Math.PI * i) / of - Math.PI / 2;
  return [
    centre[0] + Math.cos(angle) * radius * reach,
    centre[1] + Math.sin(angle) * radius * reach,
  ];
}
