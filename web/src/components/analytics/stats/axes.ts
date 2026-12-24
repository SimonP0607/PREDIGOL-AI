/** The arithmetic of the charts drawn by hand: where an axis puts its numbers and where a bar puts its own. */

/** From zero to the first round number over the highest one: the chart cut «2,85», and nobody reads a line by it (UX-436). */
export function roundTicks(values: readonly (number | null)[]): number[] {
  const top = Math.max(0, ...values.map((v) => v ?? 0));
  const step = top > 5 ? 2 : top > 2 ? 1 : 0.5;
  return Array.from({ length: Math.max(2, Math.ceil(top / step)) + 1 }, (_, i) => i * step);
}

/** What a 12 px number takes past the end of its bar. */
export const NUMBER = 14;

/** Where a bar's number starts: past its end or, when the league's mark would strike it through, past the mark (UX-436). */
export function numberFrom(bar: number, mark: number): number {
  return mark > bar && mark < bar + NUMBER ? mark : bar;
}
