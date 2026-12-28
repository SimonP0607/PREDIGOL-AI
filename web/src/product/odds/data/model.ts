/**
 * The odds as Cuotas takes them (plan Cuotas, ola 3; UX-514).
 *
 * These are LOCAL types, structurally identical to the API's mirror (`web/src/lib/api/v1/types_odds_explorer.ts`, BE-011): the same names and
 * fields, decimals as strings ("1.95") and instants as ISO-8601 UTC strings, so an API answer is handed straight in. What the page needs
 * from the data layer is `OddsData` below: one hook per endpoint, which `apiData.ts` implements with react-query and the tests with `fake.ts`.
 */

import type { ExchangeKey } from "@/lib/api/v1/types_exchanges";
import type { FollowSet } from "@/product/favorites/follow";
import type { MyPlaces } from "@/product/houses/useMyPlaces";

/** A decimal as the API sends it: text, never a float. */
export type Dec = string;
/** An ISO-8601 UTC instant. */
export type Iso = string;

export interface TeamBadge {
  id: number;
  name: string;
  logo_url: string | null;
}

export interface CompetitionBadge {
  id: number;
  name: string;
  country: string | null;
  logo_url: string | null;
  flag_url: string | null;
}

/** A competition of the board with what a list of the day is ordered by, as in Partidos (UX-514). */
export interface OddsCompetition extends CompetitionBadge {
  /** The league's number in the match feed; absent from an API older than the page. */
  provider_league_id?: number;
  /** The owner's priority group, 1 to 4. */
  priority_group?: number;
}

// ── GET /odds/families ──────────────────────────────────────────────────────────────────────────────────────────────

export interface OddsMarketInfo {
  /** The stable tax-v3 key of the market, without its period: "corners.total", "player.anytime_scorer". */
  key: string;
  family: string;
  kind: string;
  subject: "match" | "home" | "away" | "player" | "keeper";
  /** A subset of "FT", "1H", "2H", "INTERVAL". */
  periods: string[];
  has_line: boolean;
  /** A fair price can be worked out at all (exhaustive selections with a method; it still needs 3 complete bookmakers). */
  fair: boolean;
  /** One of the five markets Mi Parlay takes. */
  parlay: boolean;
  fixtures: number;
  max_books: number;
}

export interface OddsFamily {
  key: string;
  fixtures: number;
  markets: OddsMarketInfo[];
}

/** Hoy, Mañana, Pasado mañana (Bogota). */
export type DayKey = "today" | "tomorrow" | "day_after";

export interface OddsDay {
  key: DayKey;
  bogota_date: string;
  fixtures: number;
}

/** Only the families and markets with prices in the window. */
export interface OddsFamilies {
  window_hours: number;
  window_day?: DayKey | null;
  /** The three days with their matches, under the same country and competition filters. */
  days?: OddsDay[];
  families: OddsFamily[];
  book_enabled: boolean;
  generated_at: Iso;
}

// ── GET /odds/board ─────────────────────────────────────────────────────────────────────────────────────────────────

export interface OddsSelectionPrice {
  /** A vocabulary code: "Home", "Draw", "Away", "Over", "Under", "Yes", "No", an exact score "2:1"... */
  selection: string;
  /** The player of a player prop. */
  player: string | null;
  /** The selection's OWN line: an Asian handicap's away side is at -h. */
  line: Dec | null;
  best_odds: Dec;
  bookmaker_id: number;
  n_books: number;
  fair_odds: Dec | null;
  /** best_odds · p_fair - 1, only with fair_odds. */
  price_edge: Dec | null;
  outlier: boolean;
  /** A classic market, not a quarter line, not an outlier, the row not stale and the match not started. */
  parlay_ok: boolean;
  /** The page's own, in «Las mías» (`board/mine.ts`): the best of all, the one «Mi parlay» takes, while this one is the reader's. */
  of_all?: OddsSelectionPrice;
}

export interface OddsBoardRow {
  fixture_id: number;
  kickoff_at: Iso;
  competition_id: number;
  home: TeamBadge;
  away: TeamBadge;
  /** The line shown (an Asian handicap's: the home line). */
  line: Dec | null;
  /** Every line this row has, sorted. */
  lines: Dec[];
  selections: OddsSelectionPrice[];
  /** When its answer was first fetched. */
  captured_at: Iso;
  /** When that answer was last read: the row's age (UX-501). Absent from an API older than the page. */
  checked_at?: Iso;
  provider_update_at: Iso | null;
  /** "stale": a scheduled capture or refresh was missed (the shared freshness rule). */
  state: "current" | "stale";
  /** With `houses` (UX-568): every bookmaker's price of the line shown, in the order of `selections`. */
  books?: Array<{ bookmaker_id: number; odds: Array<Dec | null> }> | null;
  /** With `houses`: the same line at Kalshi, Polymarket and Smarkets, after their fee. */
  exchanges?: Array<{ exchange: ExchangeKey; odds: Array<Dec | null> }> | null;
  /** The page's own, in «Las mías»: the prices of the match that somebody else pays above the reader's, or that theirs do not have. */
  better?: OddsSelectionPrice[];
}

export interface BookmakerRef {
  id: number;
  name: string;
}

export interface OddsBoardPage {
  market: OddsMarketInfo;
  period: string;
  rows: OddsBoardRow[];
  total: number;
  next_cursor: string | null;
  /** The dictionary of the rows' competitions. */
  competitions: OddsCompetition[];
  bookmakers: BookmakerRef[];
  generated_at: Iso;
}

// ── GET /matches/{id}/odds-book ─────────────────────────────────────────────────────────────────────────────────────

export interface OddsBookLine {
  line: Dec | null;
  selections: OddsSelectionPrice[];
  /** Each bookmaker's odds, in the order of `selections` (null: it does not quote that one). */
  books: Array<{ bookmaker_id: number; odds: Array<Dec | null> }>;
}

export interface OddsBookMarket {
  info: OddsMarketInfo;
  period: string;
  main_line: Dec | null;
  lines: OddsBookLine[];
}

export interface MatchOddsBook {
  fixture_id: number;
  kickoff_at: Iso;
  captured_at: Iso | null;
  provider_update_at: Iso | null;
  state: "current" | "stale" | "none";
  families: Array<{ key: string; markets: OddsBookMarket[] }>;
  bookmakers: BookmakerRef[];
}

// ── GET /odds/fixtures/{id}/movement ────────────────────────────────────────────────────────────────────────────────

/** The best price of one selection at one capture (outliers left out by the API). */
export interface OddsMovementPoint {
  /** The capture's instant. */
  at: Iso;
  best_odds: Dec;
  bookmaker_id: number;
  n_books: number;
}

export interface OddsMovementSeries {
  selection: string;
  /** The selection's own line (an Asian handicap's away side: -h). */
  line: Dec | null;
  points: OddsMovementPoint[];
}

export interface OddsMovement {
  fixture_id: number;
  market: string;
  period: string;
  /** The line followed (the market's main line when none was asked for). */
  line: Dec | null;
  /** False for a type without stored history: nothing to draw. */
  available: boolean;
  /** Where the history comes from: the five classic markets' snapshots, or the extracted types' quotes. */
  source: "snapshots" | "quotes" | null;
  series: OddsMovementSeries[];
  bookmakers: BookmakerRef[];
}

// ── what the page asks the data layer for ───────────────────────────────────────────────────────────────────────────

/** GET /odds/families: the markets of a day of Bogota (AP-C01), and how many matches each of the three days has. */
export interface FamiliesQuery {
  day: DayKey;
}

/** GET /odds/board: one market of a day, by league. The page searches and filters what it has read. */
export interface BoardQuery extends FamiliesQuery {
  market: string;
  period: string;
  /** "main", or a decimal ("2.5", "-0.25"). */
  line: string;
  /** Rows per answer, 200 at most. */
  limit: number;
  /** Also what every house and every market pays: «Las mías» (UX-568). */
  houses?: boolean;
}

export interface MovementQuery {
  market: string;
  period: string;
  line: Dec | null;
}

/** How a live hook refreshes. */
export interface LiveOptions {
  /** «Pausar actualizaciones» (WCAG 2.2.2): no refetch on a timer while true. */
  paused: boolean;
  /** False: nothing to ask yet (the families have not said which market there is). */
  enabled: boolean;
}

/** react-query's answer, reduced to what the page reads. */
export interface Loadable<T> {
  data: T | undefined;
  /** Nothing to show yet: the first load. */
  isPending: boolean;
  /** The last fetch failed; `data`, when there is some, is the previous answer. */
  isError: boolean;
  error: unknown;
  /** A fetch is running: a refresh, or another query's while the previous data stays on screen. */
  isFetching: boolean;
  /** The data on show is the previous query's, kept while this one loads (keepPreviousData). */
  isPlaceholderData: boolean;
  /** When the data on show arrived, in ms since the epoch; 0 without data. */
  updatedAt: number;
  refetch: () => void;
}

/** The board's cursor pages: a day with more matches than one answer holds goes on in the next. */
export interface BoardPages extends Loadable<OddsBoardPage[]> {
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  fetchNextPage: () => void;
}

/**
 * The page's data layer: one hook per endpoint. Each member is called as a hook (unconditionally, in the same order on
 * every render), so the wiring can implement it with react-query; the object itself must be stable (a module constant).
 */
export interface OddsData {
  useFamilies(q: FamiliesQuery, live: LiveOptions): Loadable<OddsFamilies>;
  useBoard(q: BoardQuery, live: LiveOptions): BoardPages;
  /** Asked only while «Subidas y bajadas» is open. */
  useMovement(fixtureId: number, q: MovementQuery, enabled: boolean): Loadable<OddsMovement>;
  /** What the reader follows; null while unknown or with personalisation off: «Mis equipos y ligas» is not offered then. */
  useFollow(): FollowSet | null;
  /** The reader's houses and markets: what «Las mías» shows (UX-568). */
  usePlaces(): MyPlaces;
}
