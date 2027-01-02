/** How the builder chose the selections of a parlay, in the reader's words: the same lines on the page and in its sheet. */
import type { BuilderReading, BuiltParlay } from "@/lib/api/v1/types_builder";
import { t } from "@/lib/i18n";
import { fmtPct, formatOdds, localDecimalText } from "@/lib/i18n/format";

/** The same of one built from the readings of the matches (IA-726): what it came from, in which house, and by how much it usually fails. */
function readingLines(body: BuiltParlay, r: BuilderReading): string[] {
  const why = "parlays.builder.result.why.reading";
  return [
    t(`${why}.reasons`, { count: r.with_reasons, legs: body.legs.length }),
    t(`${why}.least`),
    t(`${why}.house`, { book: r.bookmaker }),
    t(`${why}.against`),
    t(`${why}.hardest`, { n: r.hardest + 1, share: fmtPct(r.falls_by_one, 0) }),
    ...(r.units
      ? [t("parlays.reading.units", { units: localDecimalText(String(Number(r.units))) })]
      : []),
  ];
}

/** How the selections were chosen, a line each: what they came from, and what is asked of each and of them together. */
export function chosenLines(body: BuiltParlay): string[] {
  if (body.reading) return readingLines(body, body.reading);
  const f = body.funnel;
  const why = "parlays.builder.result.why";
  return [
    t(`${why}.funnel`, { passing: f.passing, combinable: f.combinable, matches: f.matches }),
    t(`${why}.value`),
    t(`${why}.apart`),
    t(`${why}.cap`, { max: formatOdds(f.max_odds ?? null) }),
    t(`${why}.better`),
    t(`${why}.news`),
    ...(body.correlated_pairs > 0 ? [t(`${why}.together`, { count: body.correlated_pairs })] : []),
  ];
}
