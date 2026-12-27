/**
 * «Mercados», each market once (UX-524). The houses price the same bet for the match and for each team, and again for each half, and the
 * catalogue lists them one by one: «Más/menos goles», «Más/menos goles · Valencia (local)», «Más/menos goles · Betis (visitante)», and six times
 * more in «Por tiempos». The page says the bet once and, inside, whose goals and which half. Pure.
 */
import type { MarketView } from "./marketCatalog";

export interface MarketGroup {
  /** The first of its markets in the catalogue's order: the group's identity on the page. */
  id: string;
  /** «Más/menos goles»; with one market alone, its whole title, the team included. */
  title: string;
  views: readonly MarketView[];
}

/** Whose count a market prices, and of which part of the match, in the order the page offers them. */
export const SUBJECTS = ["match", "home", "away"] as const;
export const SPANS = ["FT", "1H", "2H"] as const;

/** The markets of a category with the same bet together, in the order their first one came. */
export function groupMarkets(views: readonly MarketView[]): MarketGroup[] {
  const by = new Map<string, MarketView[]>();
  for (const v of views) {
    const key = v.code ?? v.id;
    const together = by.get(key);
    if (together) together.push(v);
    else by.set(key, [v]);
  }
  return [...by.values()].flatMap((all) => {
    const first = all[0];
    if (!first) return [];
    return [{ id: first.id, title: (all.length > 1 && first.name) || first.title, views: all }];
  });
}

/** What the group lets the reader choose between, in the page's order: one alone is no choice. */
export function partsOf(views: readonly MarketView[]): { subjects: string[]; spans: string[] } {
  const of = (order: readonly string[], one: (v: MarketView) => string | undefined) => {
    const have = new Set(views.map(one));
    return order.filter((x) => have.has(x));
  };
  return { subjects: of(SUBJECTS, (v) => v.subject), spans: of(SPANS, (v) => v.span) };
}

/**
 * The market of that team and that half. A house does not price every pair (the first half's corners, only those of the match): then the one
 * that has what was just asked for, whatever the other was.
 */
export function viewAt(
  views: readonly MarketView[],
  asked: { subject?: string | undefined; span?: string | undefined },
  now: MarketView,
): MarketView {
  const subject = asked.subject ?? now.subject;
  const span = asked.span ?? now.span;
  return (
    views.find((v) => v.subject === subject && v.span === span) ??
    views.find((v) => (asked.span ? v.span === span : v.subject === subject)) ??
    now
  );
}
