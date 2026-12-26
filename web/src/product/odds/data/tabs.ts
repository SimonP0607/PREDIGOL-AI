/**
 * The families «Más mercados» lists and the markets of each. Pure: no React here.
 *
 * Principales · Goles · Primer y segundo tiempo · Hándicaps · Córners · Tarjetas · Jugadores · Más. «Principales» is the five markets Mi parlay takes and
 * the rest of the family Resultado (draw no bet, European handicap); «Hándicaps» is a VIEW that gathers the Asian and European handicaps of
 * every family, which stay in their own family too; «Más» holds shots, goalkeepers, specials, timing and qualification, and fouls, offsides
 * and tackles when they have data. Only what the day has prices for is there, each market with its number of matches.
 *
 * A market's periods (match, first half, second half) are those of every family it is filed in: tax-v3 keeps the first-half total under
 * «Primer y segundo tiempo» and the match's under «Goles», and the reader of «Más o menos goles» switches between them on the page.
 */
import { t } from "../oddsText";
import { familiesFirst } from "@/product/favorites/follow";
import { fold } from "@/lib/fold";
import { compareMarkets, comparePeriods, familyName, isClassic, isHandicap } from "./markets";
import { marketWords } from "./marketNames";
import type { OddsFamily, OddsMarketInfo } from "./model";

export const TAB_KEYS = [
  "main",
  "goals",
  "halves",
  "handicaps",
  "corners",
  "cards",
  "players",
  "more",
] as const;
export type TabKey = (typeof TAB_KEYS)[number];

/** «Principales», «Goles»... «Más». */
export function tabName(key: TabKey): string {
  return t(`oddspage.tab.${key}`);
}

/** A family's own tab; any other family (shots, goalkeepers, specials, timing, qualification...) goes to «Más». */
const OWN_TAB: Readonly<Record<string, TabKey>> = {
  result: "main",
  goals: "goals",
  goals_half: "halves",
  corners: "corners",
  cards: "cards",
  players: "players",
};

/** Not shown in this version (plan, decision 4): the provider's «other sports». */
const HIDDEN_FAMILIES = new Set(["other_sport"]);

/** «Más» lists its families in this order (its chips are grouped by family). */
const MORE_ORDER: readonly string[] = [
  "shots",
  "saves",
  "special",
  "timing",
  "advance",
  "fouls",
  "offsides",
  "tackles",
];

export function ownTab(family: string): TabKey {
  return OWN_TAB[family] ?? "more";
}

export interface PeriodOption {
  period: string;
  /** How many matches have it, when the families say so exactly (an entry with that period alone); null: not known. */
  fixtures: number | null;
}

export interface TabMarket {
  key: string;
  /** The entry this tab lists (its own family's first): what names it and says what it is. */
  info: OddsMarketInfo;
  family: string;
  periods: PeriodOption[];
  /** The period the chip opens on: this tab's first (the halves' opens the first one). */
  defaultPeriod: string;
  fixtures: number;
}

export interface FamilyTab {
  key: TabKey;
  fixtures: number;
  markets: TabMarket[];
}

interface Entry {
  info: OddsMarketInfo;
  family: string;
}

/** The tabs a market of this family is listed in. */
function tabsOf(entry: Entry): TabKey[] {
  const tabs: TabKey[] = [ownTab(entry.family)];
  if (isClassic(entry.info) && !tabs.includes("main")) tabs.push("main");
  if (isHandicap(entry.info)) tabs.push("handicaps");
  return tabs;
}

function periodOptions(entries: readonly OddsMarketInfo[]): PeriodOption[] {
  const known = new Map<string, number | null>();
  for (const e of entries) {
    for (const p of e.periods) {
      // A count is the entry's own only when the entry has that period alone.
      const count = e.periods.length === 1 ? e.fixtures : null;
      const held = known.get(p);
      known.set(p, count === null ? (held ?? null) : Math.max(held ?? 0, count));
    }
  }
  return [...known.keys()]
    .sort(comparePeriods)
    .map((period) => ({ period, fixtures: known.get(period) ?? null }));
}

function familyRank(tab: TabKey, family: string): number {
  if (ownTab(family) === tab) {
    const i = MORE_ORDER.indexOf(family);
    return tab === "more" ? (i < 0 ? MORE_ORDER.length : i) : 0;
  }
  return MORE_ORDER.length + 1;
}

/** The tabs of these families, in their fixed order; a tab without a market is left out. */
export function buildTabs(
  families: readonly OddsFamily[] | undefined,
  followed: readonly string[] = [],
): FamilyTab[] {
  const entries: Entry[] = [];
  const familyFixtures = new Map<string, number>();
  for (const f of families ?? []) {
    if (HIDDEN_FAMILIES.has(f.key)) continue;
    familyFixtures.set(f.key, f.fixtures);
    for (const info of f.markets) entries.push({ info, family: f.key });
  }
  const byKey = new Map<string, OddsMarketInfo[]>();
  for (const e of entries) byKey.set(e.info.key, [...(byKey.get(e.info.key) ?? []), e.info]);

  const members = new Map<TabKey, Map<string, Entry[]>>();
  for (const e of entries) {
    for (const tab of tabsOf(e)) {
      const keys = members.get(tab) ?? new Map<string, Entry[]>();
      keys.set(e.info.key, [...(keys.get(e.info.key) ?? []), e]);
      members.set(tab, keys);
    }
  }

  const tabs: FamilyTab[] = [];
  for (const key of TAB_KEYS) {
    const keys = members.get(key);
    if (!keys || keys.size === 0) continue;
    const markets: TabMarket[] = [...keys.entries()].map(([marketKey, listed]) => {
      const sorted = [...listed].sort(
        (a, b) => familyRank(key, a.family) - familyRank(key, b.family),
      );
      const first = sorted[0] as Entry;
      const periods = periodOptions(byKey.get(marketKey) ?? []);
      const ownPeriods = sorted.flatMap((e) => e.info.periods).sort(comparePeriods);
      return {
        key: marketKey,
        info: first.info,
        family: first.family,
        periods,
        defaultPeriod: ownPeriods[0] ?? periods[0]?.period ?? "FT",
        fixtures: Math.max(0, ...listed.map((e) => e.info.fixtures)),
      };
    });
    markets.sort((a, b) => {
      if (key === "more") {
        const d = familyRank(key, a.family) - familyRank(key, b.family);
        if (d !== 0) return d;
      }
      return compareMarkets(a.info, b.info, key === "main");
    });
    // A tab's matches: its families' own count where it has them (exact), else its busiest market's.
    const own = [...familyFixtures].filter(([f]) => ownTab(f) === key).map(([, n]) => n);
    tabs.push({ key, markets, fixtures: Math.max(0, ...own, ...markets.map((m) => m.fixtures)) });
  }
  // The families the reader follows come right after the first tab (AP-B05); the product's own order otherwise.
  const order = familiesFirst(
    tabs.map((x) => x.key),
    followed,
  );
  return order.map((k) => tabs.find((x) => x.key === k) as FamilyTab);
}

/** The period to show: the one asked for when the market has it, else the market's own first. */
export function periodOf(market: TabMarket, wanted: string | null): string {
  return wanted && market.periods.some((p) => p.period === wanted) ? wanted : market.defaultPeriod;
}

export interface MarketHit {
  tab: TabKey;
  market: TabMarket;
}

/**
 * The markets a search names («córners», «goleador», «hándicap»): every word of the query in the market's name or the others it goes by,
 * its family's or its tab's, accents and case aside. One hit per market, in its own family's tab where it has one.
 */
export function searchMarkets(tabs: readonly FamilyTab[], query: string, limit = 6): MarketHit[] {
  const words = fold(query.trim()).split(/\s+/).filter(Boolean);
  if (words.join("").length < 3) return [];
  const best = new Map<string, MarketHit>();
  for (const tab of tabs) {
    for (const market of tab.markets) {
      const hay = fold(
        `${marketWords(market.info)} ${familyName(market.family)} ${tabName(tab.key)}`,
      );
      if (!words.every((w) => hay.includes(w))) continue;
      const held = best.get(market.key);
      const home = ownTab(market.family) === tab.key;
      if (!held || (home && ownTab(held.market.family) !== held.tab)) {
        best.set(market.key, { tab: tab.key, market });
      }
    }
  }
  const place = (h: MarketHit) => {
    const tab = tabs.find((x) => x.key === h.tab);
    return TAB_KEYS.indexOf(h.tab) * 1000 + (tab ? tab.markets.indexOf(h.market) : 0);
  };
  return [...best.values()].sort((a, b) => place(a) - place(b)).slice(0, limit);
}
