/**
 * «Córners, tarjetas y mitades» for a reader (IA-479, FBI_FAMILY_READERS; contract of 16-dic, section 6; lámina P17, approved by
 * the owner on 18-dic-2026; UX-334): what may be drawn of the families' section, and in which order. Only calibrated lines are ever
 * drawn (the API sends a reader nothing else; this keeps it so if it ever did). Three groups - corners, cards, halves -, each
 * market in a fixed order, its lines from the lowest; a market of over and under reads as a table, one of three outcomes as a line.
 */
import type { FamilyLine, FamilyMarket, ForecastBasis } from "@/lib/api/v1/types_forecast";
import { toNumber } from "@/lib/i18n/format";

export type FamilyGroupKey = "corners" | "cards" | "halves";

const GROUP_OF_FAMILY: Readonly<Record<string, FamilyGroupKey>> = {
  CORNERS: "corners",
  CARDS: "cards",
  YELLOW: "cards",
  GOALS_HALF: "halves",
};

const GROUP_ORDER: readonly FamilyGroupKey[] = ["corners", "cards", "halves"];

const MARKET_ORDER: readonly string[] = [
  "CORNERS_OU",
  "CORNERS_OU_HOME",
  "CORNERS_OU_AWAY",
  "CORNERS_1X2",
  "CARDS_OU",
  "CARDS_OU_HOME",
  "CARDS_OU_AWAY",
  "YELLOW_OU",
  "YELLOW_OU_HOME",
  "YELLOW_OU_AWAY",
  "HSH",
  "HSH_HOME",
  "HSH_AWAY",
];

/** The bases a reader's line may carry, each with its tag and its sentence. */
export const SHOWN_BASES = ["champion", "verified"] as const;
export type ShownBasis = (typeof SHOWN_BASES)[number];

export interface ReaderLine {
  line: FamilyLine;
  value: number;
  basis: ShownBasis | null;
}

export interface ReaderMarket {
  market: FamilyMarket;
  /** Over and under, one row per line; otherwise one line of outcomes (who takes more corners, the half with more goals). */
  kind: "ou" | "outcomes";
  lines: ReaderLine[];
}

export interface ReaderGroup {
  key: FamilyGroupKey;
  markets: ReaderMarket[];
}

function shownBasis(b: ForecastBasis | string | null | undefined): ShownBasis | null {
  return (SHOWN_BASES as readonly string[]).includes(b ?? "") ? (b as ShownBasis) : null;
}

function calibrated(market: FamilyMarket, line: FamilyLine): boolean {
  return (line.calibration ?? market.calibration) === "CALIBRATED";
}

function isOverUnder(line: FamilyLine): boolean {
  const words = line.outcomes.map((o) => o.selection.trim().toLowerCase()).sort();
  return words.length === 2 && words[0] === "over" && words[1] === "under";
}

function rank(key: string): number {
  const i = MARKET_ORDER.indexOf(key);
  return i === -1 ? MARKET_ORDER.length : i;
}

/** The groups to draw, or none: calibrated lines only, groups and markets in a fixed order, lines from the lowest. */
export function readerGroups(markets: readonly FamilyMarket[]): ReaderGroup[] {
  const groups = new Map<FamilyGroupKey, ReaderMarket[]>();
  for (const market of markets) {
    const key = GROUP_OF_FAMILY[market.family];
    if (!key) continue;
    const lines = market.lines
      .filter((l) => calibrated(market, l) && l.outcomes.length > 0)
      .map((l) => ({ line: l, value: toNumber(l.line) ?? 0, basis: shownBasis(l.basis) }))
      .sort((a, b) => a.value - b.value);
    if (lines.length === 0) continue;
    const kind = lines.every((l) => isOverUnder(l.line)) ? "ou" : "outcomes";
    const list = groups.get(key) ?? [];
    list.push({ market, kind, lines });
    groups.set(key, list);
  }
  return GROUP_ORDER.filter((k) => groups.has(k)).map((k) => ({
    key: k,
    markets: (groups.get(k) ?? []).sort((a, b) => rank(a.market.market) - rank(b.market.market)),
  }));
}

/** How many lines the block holds (said on its folded head). */
export function lineCount(groups: readonly ReaderGroup[]): number {
  return groups.reduce((n, g) => n + g.markets.reduce((m, k) => m + k.lines.length, 0), 0);
}

/** The bases its lines carry, in a fixed order: each is told once, under the block. */
export function basesIn(groups: readonly ReaderGroup[]): ShownBasis[] {
  const seen = new Set(
    groups.flatMap((g) => g.markets.flatMap((m) => m.lines.map((l) => l.basis))),
  );
  return SHOWN_BASES.filter((b) => seen.has(b));
}

/** Whose count a market of one team reads: the API's `side`, else the key's ending. */
export function sideOf(market: Pick<FamilyMarket, "market" | "side">): "home" | "away" | null {
  if (market.side === "home" || market.side === "away") return market.side;
  if (market.market.endsWith("_HOME")) return "home";
  if (market.market.endsWith("_AWAY")) return "away";
  return null;
}
