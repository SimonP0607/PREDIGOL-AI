/**
 * The figures of the public page (UX-624), read in PrediGol on 31 December 2026 and fixed: whoever has no account asks the API nothing.
 * They carry their date on the page. To bring them up to date, read them again and change that date with them (words.ts).
 */
import type { Locale } from "@/lib/i18n/catalogs";

/** «Quién gana» in the 90 days to 31-Dec-2026, by ranges: what was said on average, what happened, and how many times it was said (`/transparency`). */
export interface SaidRange {
  low: number;
  said: number;
  happened: number;
  times: number;
}
export const SAID: readonly SaidRange[] = [
  { low: 30, said: 35, happened: 35, times: 2405 },
  { low: 40, said: 45, happened: 46, times: 1930 },
  { low: 50, said: 55, happened: 54, times: 1317 },
  { low: 60, said: 65, happened: 64, times: 892 },
  { low: 70, said: 74, happened: 73, times: 515 },
  { low: 80, said: 84, happened: 85, times: 265 },
  { low: 90, said: 93, happened: 94, times: 66 },
];
/** The one the page opens with. */
export const FIRST_SAID: SaidRange = SAID[3]!;

/** Aston Villa – Leeds, 26-Dec-2026: the three percentages and the best of the ten bookmakers' odds, read the day before. */
export const MATCH = {
  home: "Aston Villa",
  away: "Leeds",
  forecast: { home: 44, draw: 27, away: 29 },
  best: { home: 2.22, draw: 3.62, away: 3.47 },
} as const;

/** The hundred lights: in which order they come on. Shuffled once and kept, so that the server and every visit draw the same stand. */
export const LIGHTS: readonly number[] = shuffled(100, 11);

/** 0…n-1 in an order that a seed fixes (a linear congruential generator: this is drawing, not chance). */
function shuffled(n: number, seed: number): number[] {
  const out = Array.from({ length: n }, (_, i) => i);
  let x = seed;
  for (let i = n - 1; i > 0; i--) {
    x = (x * 1103515245 + 12345) % 2147483648;
    const j = Math.floor((x / 2147483648) * (i + 1));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }
  return out;
}

/** How far down each seat of a row of twenty sits, in pixels: the stand curves like the one behind the pitch. */
export function dip(index: number): number {
  const off = ((index % 20) - 9.5) / 9.5;
  return Math.round(26 * (1 - off * off));
}

/** 2405 as «2.405» or «2,405»: the browser's own Spanish leaves four figures without the point the rest of the page has. */
export const thousands = (n: number, locale: Locale): string =>
  String(n).replace(/\B(?=(\d{3})+$)/g, locale === "es" ? "." : ",");
