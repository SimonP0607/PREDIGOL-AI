/**
 * The Mercados tab before kick-off by category (plan Partidos y Match Center, F4b: M1-M4). Pure.
 *
 * One shape for every market on show, whichever its source: «Destacados» are the five markets of the match itself
 * (GET /matches/{id}, the ones that are settled and go to the parlay), the categories are the catalogue's
 * (GET /matches/{id}/markets/catalog?category=, each price the one IN FORCE). A market is its rows - one per line, the
 * main one first in view -, each selection's best price with its bookmaker and since when, and every bookmaker's price.
 *
 * The API names a market by stable keys (code, period, subject, selection); the words are here, in the reader's
 * language, and a key without a translation reads as a generic text, never as the key itself.
 */
import type { SelectionQuotes } from "@/lib/api/v1/types_profile";
import type {
  CatalogCategory,
  MarketCatalogCategory,
  MarketCatalogMarket,
  MarketCatalogSelection,
} from "@/lib/api/v1/types_market_catalog";
import { t, translateOr } from "@/lib/i18n";
import { fmtLine, toNumber } from "@/lib/i18n/format";
import { MARKETS, catalogueMarket, marketName } from "@/product/shared/markets";
import { bookRows, openingNote } from "./books";
import { housesOf, type House } from "./myBooks";
import { mostBalanced, SELECTIONS, tileLabel, type BestPrice, type MarketBoard } from "./model";
import { scoreSelection } from "./scoreSelections";

type Sides = { home: string; away: string };

/** «Destacados» and the catalogue's categories: what the chips switch between. */
export type MarketsView = "featured" | CatalogCategory;

/** The highlights, in this order: 1X2, over/under 2.5 and both teams score. */
export const FEATURED: readonly string[] = ["1X2", "OU", "BTTS"];
/** The other two of the five: in «Resultado», or among the highlights while the catalogue has no «Resultado». */
const RESULT_FIVE: readonly string[] = ["AH", "DC"];
/** The over/under line the highlights open on. */
export const FEATURED_OU_LINE = 2.5;

const FIVE = new Set<string>(MARKETS);

/** One bookmaker's price of a selection, in the «Ver todas las casas» table. */
export interface BookPrice {
  odds: string;
  /** When it was last read (the catalogue); null where it is not known. */
  since: string | null;
  /** The first price we saw from this bookmaker (the five markets only): the arrow beside the price. */
  firstSeen: string | null;
  /** The highest price of the selection among the bookmakers: PrediGol gold. */
  best: boolean;
}

export interface BookLine {
  bookmaker: string;
  cells: Array<BookPrice | null>;
}

export interface ViewRow {
  key: string;
  /** Over/under: the total; handicap: the home side's; null for a market without lines. */
  line: number | null;
  cells: Array<BestPrice | null>;
  /** Every bookmaker's price of this row's selections (empty when not loaded). */
  books: BookLine[];
  /** Per cell, every house's price with its id, for «Mis casas» (BE-132); null for a cell without a price or books loaded. */
  houses?: Array<House[] | null> | undefined;
  /** Under a tile, per cell: «primera cuota vista 2,10» when the best price is no longer the first one seen. */
  notes?: Array<string | null> | undefined;
}

export interface ViewColumn {
  selection: string;
  /** What heads the column of a line table, or names the tile. */
  label: string;
}

export interface MarketView {
  /** The market's identity on the page: 1X2, OU... for the five; the catalogue's key for the others. */
  id: string;
  /** The catalogue's key (`code.period.subject`): what a link from Cuotas names. Empty for the match's own highlights. */
  key: string;
  title: string;
  /** A catalogue market's name without its team, its code, whose count it prices and of which part of the match: what joins the same bet in one card. */
  name?: string | undefined;
  code?: string | undefined;
  subject?: string | undefined;
  span?: string | undefined;
  /** 90', 1.er tiempo, 2.º tiempo (the catalogue's markets). */
  period: string | null;
  /** One of the five settled markets: its prices go to the parlay and can be saved. Null: shown, never settled. */
  parlay: string | null;
  /**
   * A catalogue market the server takes in Mi parlay now (plan EA, EA-503; FBI_PARLAY_MARKETS_V2), and what it settles with.
   * Its prices are chosen like the five's; never saved to «Mis picks». Absent: shown only.
   */
  catalogParlay?: "score" | "stats" | "player" | undefined;
  /**
   * How the rows read: "ou" a total per row, "ah" a handicap per row, "eh" a European handicap per row (IA-574: the result with
   * the home side given that many goals, the same number on its three selections), null a single row of selections.
   */
  lines: "ou" | "ah" | "eh" | null;
  /** The exact scores: the likeliest first, and most of them behind «Ver N marcadores más». */
  scores?: true | undefined;
  columns: ViewColumn[];
  rows: ViewRow[];
  /** The row shown first (the most balanced line, or the one the highlights ask for). */
  main: number;
  /** Bookmakers that price the market. */
  books: number;
}

const same = (a: number, b: number) => Math.abs(a - b) < 1e-6;

/**
 * The row whose two sides' prices are closest (`sides`: their columns); otherwise the one most bookmakers quote. One that a parlay takes goes
 * before a quarter one (UX-577): «Más de 8,75 córners» is two bets in one, and nobody starts there.
 */
export function mainRow(
  rows: ReadonlyArray<{ line?: number | null; cells: Array<BestPrice | null> }>,
  sides: readonly [number, number] = [0, 1],
): number {
  const best = mostBalanced(rows, (r) => [r.cells[sides[0]]?.odds, r.cells[sides[1]]?.odds]);
  if (best >= 0) return best;
  const quoted = (r: { cells: Array<BestPrice | null> }) =>
    r.cells.reduce((n, c) => n + (c?.books ?? 0), 0);
  return rows.reduce((bi, r, i, all) => (quoted(r) > quoted(all[bi] ?? r) ? i : bi), 0);
}

// ── words ──────────────────────────────────────────────────────────────────────────────────────

/** «Más/menos córners · Valencia (local)»: the market's name and, for a team's market, the team. */
export function catalogTitle(
  m: Pick<MarketCatalogMarket, "code" | "subject"> & { period?: string | undefined },
  sides: Sides,
): string {
  const name = catalogueMarket(m.code, m.period ?? "FT");
  if (m.subject !== "home" && m.subject !== "away") return name;
  const team = m.subject === "home" ? sides.home : sides.away;
  return `${name} · ${t(`match.catalog.subject.${m.subject}`, { team })}`;
}

/** 90', 1.er tiempo, 2.º tiempo; a period without a translation reads as «Otro período». */
export function periodLabel(period: string): string {
  return translateOr(`match.catalog.period.${period}`, t("match.catalog.period.other"));
}

/** The words of the provider's half-time/full-time pairs («Home/Draw»): each side named. */
function sideWord(word: string, sides: Sides): string | null {
  if (word === "Home") return sides.home;
  if (word === "Away") return sides.away;
  if (word === "Draw") return t("common.draw");
  return null;
}

/**
 * A selection of a European handicap: its number is the home side's on the three of them, so the visitors read it the other way
 * round and the draw says whose it is - «Valencia -1», «Empate (Valencia -1)», «Betis +1».
 */
export function europeanLabel(selection: string, line: number, sides: Sides): string {
  if (selection === "Away") return `${sides.away} ${fmtLine(-line, true)}`;
  const home = `${sides.home} ${fmtLine(line, true)}`;
  return selection === "Home" ? home : `${t("common.draw")} (${home})`;
}

/** The same on a market already on the page, whose columns are the two teams and the draw. */
export function europeanIn(
  view: Pick<MarketView, "columns">,
  selection: string,
  line: number,
): string {
  const of = (s: string) => view.columns.find((c) => c.selection === s)?.label ?? "";
  return europeanLabel(selection, line, { home: of("Home"), away: of("Away") });
}

/**
 * A selection of a catalogue market in the reader's words: «Valencia», «Más de 9,5», «Valencia o empate», «Impar»,
 * «Valencia / Empate». `index` names one without a translation («Opción 2»), never the provider's key.
 */
export function catalogSelection(
  kind: string,
  selection: string,
  line: number | null,
  sides: Sides,
  index: number,
): string {
  const signed = kind === "asian_handicap" || kind === "european_handicap";
  const lineText = line === null ? "" : fmtLine(line, signed);
  if (kind === "exact_score" && /^\d{1,2}:\d{1,2}$/.test(selection))
    return selection.replace(":", "-");
  if (kind === "european_handicap" && line !== null) return europeanLabel(selection, line, sides);
  const said = scoreSelection(kind, selection, sides);
  if (said !== null) return said;
  if (kind === "half_time_full_time") {
    const [ht, ft, ...rest] = selection.split("/").map((w) => w.trim());
    const a = ht ? sideWord(ht, sides) : null;
    const b = ft ? sideWord(ft, sides) : null;
    if (a && b && rest.length === 0) return t("match.catalog.selection.htft", { ht: a, ft: b });
  }
  return translateOr(
    `match.catalog.selection.${kind}.${selection}`,
    t("match.catalog.selection.other", { n: index + 1 }),
    { home: sides.home, away: sides.away, line: lineText },
  ).trim();
}

// ── the five markets of the match ──────────────────────────────────────────────────────────────

function boardBooks(market: string, all: readonly SelectionQuotes[], line: number): BookLine[] {
  return bookRows(market, all, line).map((r) => ({
    bookmaker: r.bookmaker,
    cells: r.cells.map((c) =>
      c ? { odds: c.odds, since: null, firstSeen: c.opening_odds, best: c.best } : null,
    ),
  }));
}

/**
 * One of the five, from the match's own prices (the ones the parlay settles). `all` is every bookmaker's price
 * (GET /matches/{id}/markets) when it has loaded; `mainLine` the line to open on when the market has it.
 */
export function boardView(
  board: MarketBoard,
  all: readonly SelectionQuotes[] | null,
  sides: Sides,
  mainLine?: number,
): MarketView {
  const market = board.market;
  const lines = market === "OU" ? "ou" : market === "AH" ? "ah" : null;
  const sels = SELECTIONS[market] ?? [];
  const mine = all?.filter((s) => s.market_key === market) ?? [];
  const asked =
    mainLine === undefined ? -1 : board.rows.findIndex((r) => same(r.line ?? NaN, mainLine));
  return {
    id: market,
    key: "",
    title: marketName(market),
    period: null,
    parlay: market,
    lines,
    columns: sels.map((s) => ({
      selection: s,
      label:
        lines === "ou"
          ? s === "Over"
            ? t("match.markets.over")
            : t("match.markets.under")
          : lines === "ah"
            ? s === "Home"
              ? sides.home
              : sides.away
            : tileLabel(market, s, null, sides),
    })),
    rows: board.rows.map((r) => ({
      key: r.key,
      line: r.line,
      cells: r.cells,
      books: boardBooks(market, mine, r.line ?? 0),
      houses: r.cells.map((c) => {
        if (!c || all === null) return null;
        const q = mine.find(
          (s) => s.selection === c.selection && same(toNumber(s.line) ?? 0, c.line),
        );
        return q ? housesOf(q.books) : null;
      }),
      notes:
        lines === null
          ? r.cells.map((c) => (c ? openingNote(mine, c.selection, 0, c.odds) : null))
          : undefined,
    })),
    main: asked >= 0 ? asked : board.main,
    books: board.books,
  };
}

/**
 * «Destacados»: 1X2, over/under (on 2.5 when it is priced) and both teams score, in the reader's order when they keep
 * one. Handicap and double chance join them while the catalogue has no «Resultado» to hold them (`resultInCatalog`
 * false: loaded without it, or failed), so no market that was on show disappears; null while it loads.
 */
export function featuredBoards(
  boards: readonly MarketBoard[],
  resultInCatalog: boolean | null,
): MarketBoard[] {
  const wanted = resultInCatalog === false ? [...FEATURED, ...RESULT_FIVE] : FEATURED;
  return boards.filter((b) => wanted.includes(b.market));
}

// ── the catalogue ──────────────────────────────────────────────────────────────────────────────

function catalogPrice(
  market: MarketCatalogMarket,
  s: MarketCatalogSelection,
  read: string | null,
): BestPrice {
  return {
    market: market.market_key ?? market.key,
    selection: s.selection,
    line: toNumber(s.line) ?? 0,
    odds: s.best_odds,
    bookmaker: s.bookmaker,
    books: s.bookmakers,
    capturedAt: later(s.captured_at, read) ?? s.captured_at,
  };
}

function catalogBooks(
  cells: ReadonlyArray<MarketCatalogSelection | null>,
  read: string | null,
): BookLine[] {
  const names = new Map<string, BookLine>();
  cells.forEach((s, i) => {
    const top = toNumber(s?.best_odds) ?? 0;
    for (const b of s?.books ?? []) {
      const row = names.get(b.bookmaker) ?? {
        bookmaker: b.bookmaker,
        cells: cells.map(() => null),
      };
      const odds = toNumber(b.odds) ?? 0;
      row.cells[i] = {
        odds: b.odds,
        since: later(b.captured_at, read),
        firstSeen: null,
        best: odds > 0 && same(odds, top),
      };
      names.set(b.bookmaker, row);
    }
  });
  return [...names.values()].sort((a, b) => a.bookmaker.localeCompare(b.bookmaker));
}

/** The two selections whose prices say which line of a market is the balanced one, where they are not its first two. */
const EVEN: Readonly<Record<string, readonly [string, string]>> = {
  european_handicap: ["Home", "Away"],
  three_way_total: ["Over", "Under"],
  total_and_btts: ["Over/Yes", "Under/No"],
};

/**
 * A catalogue market as shown: its selections in the API's order as columns, one row per line (a handicap's away side on
 * its home line's row), the most balanced line first in view. The five settled markets keep their parlay key. `read` is when the
 * catalogue was last read, its `checked_at`: the hour of every price (UX-501). A price's own `captured_at` is since when that answer has
 * been the answer - hours before, while nobody moves -, and told as its hour it calls old a price we have just asked again.
 */
export function catalogView(
  m: MarketCatalogMarket,
  sides: Sides,
  read: string | null = null,
): MarketView {
  const lines = !m.has_line
    ? null
    : m.kind === "asian_handicap"
      ? "ah"
      : m.kind === "european_handicap"
        ? "eh"
        : "ou";
  const order: string[] = [];
  // the exact scores, the likeliest first: a house prices some fifty
  const asked =
    m.kind === "exact_score"
      ? [...m.selections].sort(
          (a, b) => (toNumber(a.best_odds) ?? 0) - (toNumber(b.best_odds) ?? 0),
        )
      : m.selections;
  for (const s of asked) if (!order.includes(s.selection)) order.push(s.selection);
  const byRow = new Map<number, Array<MarketCatalogSelection | null>>();
  for (const s of m.selections) {
    const line = toNumber(s.line) ?? 0;
    const rowLine = lines === null ? 0 : lines === "ah" && s.selection === "Away" ? -line : line;
    const key = Math.round(rowLine * 100) / 100;
    const cells = byRow.get(key) ?? order.map(() => null);
    cells[order.indexOf(s.selection)] = s;
    byRow.set(key, cells);
  }
  const rows: ViewRow[] = [...byRow.entries()]
    .sort(([a], [b]) => a - b)
    .map(([line, cells]) => ({
      key: `${m.key}|${line}`,
      line: lines === null ? null : line,
      cells: cells.map((s) => (s ? catalogPrice(m, s, read) : null)),
      books: catalogBooks(cells, read),
      houses: cells.map((s) => (s ? housesOf(s.books) : null)),
    }));
  const parlay = m.market_key && FIVE.has(m.market_key) ? m.market_key : null;
  const even = EVEN[m.kind];
  return {
    id: parlay ?? m.key,
    key: m.key,
    title: catalogTitle(m, sides),
    name: catalogueMarket(m.code, m.period),
    code: m.code,
    subject: m.subject,
    span: m.period,
    period: periodLabel(m.period),
    parlay,
    lines,
    scores: m.kind === "exact_score" ? true : undefined,
    columns: order.map((s, i) => ({
      selection: s,
      label:
        lines === "ou"
          ? s === "Over"
            ? t("match.markets.over")
            : s === "Under"
              ? t("match.markets.under")
              : catalogSelection(m.kind, s, null, sides, i)
          : catalogSelection(m.kind, s, null, sides, i),
    })),
    rows,
    main: mainRow(rows, even ? [order.indexOf(even[0]), order.indexOf(even[1])] : [0, 1]),
    books: m.bookmakers,
  };
}

/** «Más de 2,5», «Valencia +0,5», «Empate (Valencia -1)»: a selection with its line, when its market has lines. */
export function optionLabel(
  view: Pick<MarketView, "columns" | "lines">,
  column: ViewColumn,
  line: number | null,
): string {
  if (line === null) return column.label;
  if (view.lines === "ou") return `${column.label} ${fmtLine(line)}`;
  if (view.lines === "ah")
    return `${column.label} ${fmtLine(column.selection === "Away" ? -line : line, true)}`;
  if (view.lines === "eh") return europeanIn(view, column.selection, line);
  return column.label;
}

/** Who wins with each exact score: the three columns the page lays them out in, as a house does. */
export type ScoreSide = "home" | "draw" | "away";
/** Of each column, the scores shown before asking for the rest. */
export const FEW_SCORES = 3;

/**
 * The exact scores by who wins with them, the likeliest first; `at` is the score's place in the view. By PrediGol's probability where it
 * says one (`chance`), and the rest behind, as the view has them - by their price: a house pays the 0-10 at its cap of 100, less than
 * another pays the 0-2, and it went third in FC Porto – Nacional (UX-579).
 */
export function scoreColumns(
  view: Pick<MarketView, "columns">,
  chance: (selection: string) => number | null = () => null,
): Array<{ side: ScoreSide; scores: Array<{ at: number; column: ViewColumn }> }> {
  const by: Record<ScoreSide, Array<{ at: number; column: ViewColumn }>> = {
    home: [],
    draw: [],
    away: [],
  };
  view.columns.forEach((column, at) => {
    const [h, a] = column.selection.split(":").map(Number);
    if (h === undefined || a === undefined || Number.isNaN(h) || Number.isNaN(a)) return;
    by[h > a ? "home" : h < a ? "away" : "draw"].push({ at, column });
  });
  const likely = (x: { column: ViewColumn }) => chance(x.column.selection) ?? -1;
  return (["home", "draw", "away"] as const).map((side) => ({
    side,
    scores: by[side].sort((x, y) => likely(y) - likely(x)),
  }));
}

/** «Ver 44 marcadores más»: the exact scores kept behind the likeliest three of each column. Any other market shows all its selections. */
export function hiddenScores(view: Pick<MarketView, "columns" | "scores">): number {
  if (!view.scores) return 0;
  return scoreColumns(view).reduce((n, c) => n + Math.max(0, c.scores.length - FEW_SCORES), 0);
}

/** «Ver 6 líneas más»: the rows a market keeps behind its main line. */
export function hiddenLines(view: Pick<MarketView, "rows" | "lines">): number {
  return view.lines === null ? 0 : Math.max(0, view.rows.length - 1);
}

/** The bookmakers the page names in its header: the most any category or the match's own prices have in force. */
export function headerBooks(
  matchBooks: number,
  categories: readonly MarketCatalogCategory[] | null | undefined,
): number {
  return Math.max(matchBooks, ...(categories ?? []).map((c) => c.bookmakers));
}

/** The later of two instants (ISO), either of which may be missing. */
export function later(a: string | null | undefined, b: string | null | undefined): string | null {
  if (!a) return b ?? null;
  if (!b) return a;
  return Date.parse(a) >= Date.parse(b) ? a : b;
}
