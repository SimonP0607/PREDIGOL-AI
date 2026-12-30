/**
 * Every price of one match (UX-514): in a sheet over the list and, the same, at its own address (/odds/{id}).
 *
 * - «Cuotas»: the market the reader came from first, then the main three, then every other family, folded; a search finds a market or a
 *   player. Each price goes to «Mi parlay» with a tap, a market with several lines lets one be chosen, and «Comparar casas» opens, in its
 *   place, what each bookmaker pays, what it keeps and the fair price.
 * - «Subidas y bajadas»: how the best price of each selection has moved, in words and drawn.
 *
 * It reads the match's book in force (GET /matches/{id}/odds-book) and its stored history; nothing is computed here but the sum of what a
 * bookmaker keeps, plain arithmetic on the prices shown.
 */
import { Suspense, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Info, Search } from "lucide-react";
import { lazily } from "@/lib/onDemand";
import { live } from "@/lib/api/v1/queries";
import { fold, holds } from "@/lib/fold";
import { t } from "../oddsText";
import { formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { useScrollCue } from "@/lib/scrollCue";
import { cn } from "@/lib/utils";
import { GlossaryLink } from "@/components/system/GlossaryTerm";
import { fieldVariants } from "@/components/ui/field";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { Segmented } from "@/components/ui/segmented";
import {
  GroupHeading,
  OWN_GROUND,
  OwnHeading,
  OwnName,
  TopMark,
  restHeading,
} from "@/product/houses/OwnRows";
import { apart, topOf, type Places } from "@/product/houses/places";
import { useMyPlaces } from "@/product/houses/useMyPlaces";
import { catalogTarget } from "@/product/match/marketLink";
import { ErrorState, LoadingBlock } from "@/product/shared/States";
import { bookWithMatrix, MatrixNotes, useMatrixReading } from "@/product/shared/matrixModules";
import { API_ODDS_DATA } from "../data/apiData";
import { compareGrid } from "../data/compare";
import { exchangeRows } from "../data/exchanges";
import { movementLines } from "../data/history";
import { familyName, periodName, shapeOf } from "../data/markets";
import type {
  MatchOddsBook,
  OddsBookLine,
  OddsBookMarket,
  OddsBoardRow,
  TeamBadge,
} from "../data/model";
import { sameLine } from "../data/rows";
import { selectionLabel } from "../data/selections";
import { ExchangeNote, ExchangeRows, useExchanges } from "../ExchangeRows";
import { t as exchangeText } from "../exchangesText";
import { bestMargin } from "./bestMargin";
import { timeExtent } from "../movement";
import { Chip } from "./Chip";
import { LineChips } from "./LineChips";
import { marketAbout, marketNameOf, marketWords } from "../data/marketNames";
import type { Cell } from "./model";
import { mineNames, mineRow } from "./mine";
import { mineNote, notesOf } from "./notes";
import { OddsTile, type TileEnv } from "./OddsTile";

const MovementChart = lazily(() => import("./MovementChart"));

/** The match as the list or its page knows it. */
export interface OddsMatch {
  id: number;
  kickoff_at: string;
  home: TeamBadge;
  away: TeamBadge;
}

export type MatchTab = "odds" | "moves";

/** The markets it opens with, in this order, after the one the reader came from. */
export const LEAD_MARKETS: readonly string[] = ["result.1x2", "goals.total", "goals.btts"];

/** A market of the book, and the selections a search named (none: all of them). */
export interface BookEntry {
  market: OddsBookMarket;
  only: ReadonlySet<string> | null;
}

export interface BookView {
  lead: BookEntry[];
  others: { family: string; markets: BookEntry[] }[];
}

const keyOf = (s: { selection: string; player: string | null; line: string | null }) =>
  `${s.selection}|${s.player ?? ""}|${s.line ?? ""}`;

/**
 * The book in the order it is read: the market the reader came from and the main three (the whole match), then every other family. A search
 * keeps the markets it names, and of the others the selections it names: a player brings the markets he is in, with him alone (pure).
 */
export function bookView(
  book: Pick<MatchOddsBook, "families"> | undefined,
  {
    q = "",
    market = null,
    period = "FT",
    sides,
  }: {
    q?: string;
    market?: string | null;
    period?: string;
    sides?: { home: string; away: string };
  } = {},
): BookView {
  const typed = q.trim();
  const all = (book?.families ?? []).flatMap((f) =>
    f.markets.flatMap((m): { family: string; entry: BookEntry }[] => {
      if (!typed || holds(`${marketWords(m.info)} ${familyName(f.key)}`, typed))
        return [{ family: f.key, entry: { market: m, only: null } }];
      const line = lineAt(m, null);
      const named = (line?.selections ?? []).filter((s) =>
        fold(
          s.player ?? (sides ? selectionLabel(m.info, s, line?.line ?? null, sides, "full") : ""),
        ).includes(fold(typed)),
      );
      return named.length > 0
        ? [{ family: f.key, entry: { market: m, only: new Set(named.map(keyOf)) } }]
        : [];
    }),
  );
  const find = (key: string | null, at: string) =>
    all.find((x) => x.entry.market.info.key === key && x.entry.market.period === at)?.entry;
  const lead: BookEntry[] = [];
  for (const e of [find(market, period), ...LEAD_MARKETS.map((k) => find(k, "FT"))])
    if (e && !lead.includes(e)) lead.push(e);
  const rest = new Map<string, BookEntry[]>();
  for (const { family, entry } of all) {
    if (lead.includes(entry)) continue;
    rest.set(family, [...(rest.get(family) ?? []), entry]);
  }
  return { lead, others: [...rest.entries()].map(([family, markets]) => ({ family, markets })) };
}

/** The line asked for or, without one, 2.5 goals for the goals total and the market's main line for any other. */
export function lineAt(m: OddsBookMarket, line: string | null): OddsBookLine | null {
  const wanted = line ?? (m.info.key === "goals.total" ? "2.5" : null);
  return (
    (wanted === null ? undefined : m.lines.find((l) => sameLine(l.line, wanted))) ??
    m.lines.find((l) => sameLine(l.line, m.main_line)) ??
    m.lines[0] ??
    null
  );
}

/** A line of the book as a row of the board: the same rules decide what goes to «Mi parlay». */
function cellOf(match: OddsMatch, m: OddsBookMarket, line: OddsBookLine, state: string): Cell {
  const row: OddsBoardRow = {
    fixture_id: match.id,
    kickoff_at: match.kickoff_at,
    competition_id: 0,
    home: match.home,
    away: match.away,
    line: line.line,
    lines: m.lines.flatMap((l) => l.line ?? []),
    selections: line.selections,
    captured_at: match.kickoff_at,
    provider_update_at: null,
    state: state === "stale" ? "stale" : "current",
  };
  return { info: m.info, period: m.period, row, prices: line.selections };
}

/** Up to here a market shows every price at once; from here the most likely ones and a button. */
const SHOWN = 6;
/** With more selections than this a table of bookmakers is a wall: the exact score has more than a hundred. */
const COMPARED = 9;

/** A price of the table: ringed when it is the best of all; in green when it is the best of the reader's own. */
function Price({
  odds,
  best,
  top = false,
  className,
}: {
  odds: string | null;
  best: boolean;
  top?: boolean;
  className: string;
}) {
  return (
    <td
      className={cn(
        className,
        "numeric",
        top
          ? "font-bold text-primary"
          : best
            ? "font-bold text-foreground"
            : "text-muted-foreground",
      )}
    >
      {odds === null ? (
        <>
          <span aria-hidden>—</span>
          <span className="sr-only">{t("oddspage.noPrice")}</span>
        </>
      ) : (
        <span className={cn(best && "rounded px-1 py-0.5 ring-1 ring-primary/60")}>
          {formatOdds(odds)}
          <TopMark best={best} top={top} />
        </span>
      )}
    </td>
  );
}

/** What each bookmaker pays, what it keeps, and the fair price: the table under a market, opened by a tap. */
function CompareTable({
  m,
  line,
  names,
  sides,
  fixtureId,
}: {
  m: OddsBookMarket;
  line: OddsBookLine;
  names: ReadonlyMap<number, string>;
  sides: { home: string; away: string };
  fixtureId: number;
}) {
  const scroller = useRef<HTMLDivElement>(null);
  useScrollCue(scroller);
  const grid = compareGrid(
    m.info,
    line,
    [...names].map(([id, name]) => ({ id, name })),
  );
  const best = bestMargin(grid);
  const margins = grid.rows.some((r) => r.margin !== null);
  const fair = line.selections.some((s) => toNumber(s.fair_odds) !== null);
  // the one that keeps the least, first
  const rows = margins
    ? [...grid.rows].sort((a, b) => (a.margin ?? Infinity) - (b.margin ?? Infinity))
    : grid.rows;
  const cell = "px-2 py-2 text-right max-sm:px-1.5";
  const name = "sticky left-0 z-10 bg-card px-2 py-2 text-left font-medium max-sm:px-1.5";
  const columns = line.selections.length + (margins ? 2 : 1);
  // what the exchanges pay in the same line, under the houses and apart from them (UX-546)
  const others = exchangeRows(
    useExchanges(String(fixtureId)),
    { market: m.info.key, period: m.period, line: line.line },
    line.selections,
  );
  // the reader's houses and markets first (UX-568); the rest, as always
  const { mine } = useMyPlaces();
  const table = apart(mine, rows, others, (r, my) => my.providers.get(r.bookmaker_id));
  const own = table.own.map((l) =>
    l.house !== null
      ? { ...l.place, kind: null, margin: l.house.margin, cells: l.house.cells }
      : {
          ...l.place,
          kind: l.market.kind,
          margin: null,
          cells: l.market.cells.map((odds) => ({ odds, best: false })),
        },
  );
  const tops = topOf(
    own.map((r) => r.cells.map((c) => c.odds)),
    line.selections.length,
  );
  return (
    <div className="space-y-2 pt-2" data-testid="odds-compare">
      <div
        ref={scroller}
        role="region"
        aria-label={t("oddspage.compare.region", { market: marketNameOf(m.info) })}
        // a keyboard scrolls it sideways (WCAG 2.1.1); the bookmaker's column stays put
        tabIndex={0}
        className="relative scroll-fade overflow-x-auto rounded-control border border-border/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <table className="w-full min-w-max border-collapse text-small">
          <thead>
            <tr className="border-b border-border/70 text-muted-foreground">
              <th scope="col" className={name}>
                {t("oddspage.price.bookmaker")}
              </th>
              {grid.selections.map((s) => (
                <th key={keyOf(s)} scope="col" className={cn(cell, "font-medium")}>
                  <span aria-hidden>{selectionLabel(m.info, s, line.line, sides)}</span>
                  <span className="sr-only">
                    {selectionLabel(m.info, s, line.line, sides, "full")}
                  </span>
                </th>
              ))}
              {margins ? (
                <th scope="col" className={cn(cell, "font-medium")}>
                  {t("oddspage.compare.margin")}
                </th>
              ) : null}
            </tr>
          </thead>
          {mine ? (
            <tbody className="divide-y divide-border/60" data-testid="odds-compare-own">
              <OwnHeading columns={columns} className={name} none={own.length === 0} />
              {own.map((r) => (
                <tr key={r.key} data-testid="odds-compare-row" className={OWN_GROUND}>
                  <th scope="row" className={cn(name, OWN_GROUND)}>
                    <OwnName
                      name={r.name}
                      kind={r.kind ? exchangeText(`exchanges.kind.${r.kind}`) : null}
                    />
                  </th>
                  {r.cells.map((c, i) => (
                    <Price
                      key={i}
                      className={cell}
                      odds={c.odds}
                      best={c.best}
                      top={c.odds !== null && toNumber(c.odds) === tops[i]}
                    />
                  ))}
                  {margins ? (
                    <td className={cn(cell, "numeric text-muted-foreground")}>
                      {r.margin === null ? (r.kind ? null : "—") : fmtPct(r.margin)}
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          ) : null}
          <tbody className="divide-y divide-border/60">
            {mine && table.houses.length > 0 ? (
              <GroupHeading columns={columns} className={name}>
                {restHeading()}
              </GroupHeading>
            ) : null}
            {table.houses.map((r) => (
              <tr key={r.bookmaker_id} data-testid="odds-compare-row">
                <th scope="row" className={name}>
                  {r.bookmaker}
                </th>
                {r.cells.map((c, i) => (
                  <Price key={i} className={cell} odds={c.odds} best={c.best} />
                ))}
                {margins ? (
                  <td className={cn(cell, "numeric text-muted-foreground")}>
                    {r.margin === null ? "—" : fmtPct(r.margin)}
                  </td>
                ) : null}
              </tr>
            ))}
            {fair ? (
              <tr data-testid="odds-compare-fair" className="text-muted-foreground">
                <th scope="row" className={name}>
                  {t("oddspage.compare.fair")}
                </th>
                {line.selections.map((s) => (
                  <td key={keyOf(s)} className={cn(cell, "numeric")}>
                    {toNumber(s.fair_odds) === null ? "—" : formatOdds(s.fair_odds)}
                  </td>
                ))}
                {margins ? <td className={cell} /> : null}
              </tr>
            ) : null}
          </tbody>
          <ExchangeRows
            rows={table.markets}
            columns={columns}
            head={name}
            cell={cn(cell, "text-muted-foreground")}
            narrow
          />
        </table>
      </div>
      <p className="text-caption text-muted-foreground">
        {margins ? `${t("oddspage.compare.marginHelp")} ` : null}
        {fair ? `${t("oddspage.compare.fairHelp")} ` : null}
        {best
          ? t("oddspage.compare.bestOfEach", {
              combined: fmtPct(Math.max(0, best.combined)),
              from: fmtPct(best.from),
              to: fmtPct(best.to),
            })
          : null}
        {margins ? (
          <>
            {" "}
            <GlossaryLink term="margin" />
          </>
        ) : null}
      </p>
      <ExchangeNote rows={others} />
    </div>
  );
}

function MarketCard({
  entry,
  match,
  state,
  env,
  mine,
}: {
  entry: BookEntry;
  match: OddsMatch;
  state: string;
  env: TileEnv;
  mine: Places | null;
}) {
  const { market: m, only } = entry;
  const [asked, setAsked] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const seen = useExchanges(String(match.id), mine !== null && mine.exchanges.size > 0);
  const line = lineAt(m, asked);
  if (!line) return null;
  const sides = { home: match.home.name, away: match.away.name };
  const place = { market: m.info.key, period: m.period, line: line.line };
  const every = cellOf(match, m, line, state);
  // «Las mías»: what theirs pay in place of the best of all, where one of them has it
  const theirs = mine
    ? mineRow(
        {
          ...every.row,
          books: line.books,
          exchanges: exchangeRows(seen, place, line.selections).map((r) => ({
            exchange: r.key,
            odds: r.cells,
          })),
        },
        mine,
        true,
      )
    : null;
  const own = theirs?.selections.some((s) => s.of_all) ? theirs : null;
  const cell = own ? { ...every, row: own, prices: own.selections } : every;
  const selections = cell.row.selections;
  const named = only ? selections.filter((s) => only.has(keyOf(s))) : selections;
  const long = named.length > SHOWN;
  const odds = (s: (typeof named)[number]) => toNumber(s.best_odds) ?? Infinity;
  const shown = long && !all ? [...named].sort((a, b) => odds(a) - odds(b)).slice(0, SHOWN) : named;
  const lines = m.lines.flatMap((l) => toNumber(l.line) ?? []).sort((a, b) => a - b);
  const shape = shapeOf(m.info);
  const houses = line.books.filter((b) => b.odds.some((o) => o !== null)).length;
  const about = LEAD_MARKETS.includes(m.info.key) ? "" : marketAbout(m.info);
  // only of the prices on show: a search may have left one player
  const better = own?.better?.filter((b) => shown.some((s) => s.of_all === b));
  const above =
    own && shown.some((s) => s.of_all)
      ? mineNote(
          [{ ...cell, row: { ...own, selections: shown, better: better ?? [] } }],
          env.bookmakers,
          sides,
          true,
        )
      : null;
  const notes = [
    ...(above ? [above] : []),
    ...notesOf([{ ...cell, prices: shown }], env.bookmakers, env.now),
  ];
  const columns = shown.length <= 3 ? shown.length : shown.length === 4 ? 2 : 3;
  return (
    <section
      className="card-surface space-y-2.5 rounded-card p-3.5"
      data-testid="odds-match-market"
      data-market={m.info.key}
      data-period={m.period}
    >
      <div>
        <h3 className="text-subheading">
          {marketNameOf(m.info)}
          {m.period !== "FT" && m.period !== "INTERVAL" ? (
            <span className="font-normal text-muted-foreground"> · {periodName(m.period)}</span>
          ) : null}
        </h3>
        {about ? <p className="mt-0.5 text-caption text-muted-foreground">{about}</p> : null}
      </div>
      {m.info.has_line ? (
        <LineChips
          lines={lines.filter((l, i) => i === 0 || l !== lines[i - 1])}
          value={line.line ?? "main"}
          onChange={setAsked}
          signed={shape === "ah" || shape === "eh"}
        />
      ) : null}
      <div
        className="grid gap-1.5 max-[309px]:!grid-cols-1"
        style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
      >
        {shown.map((s) => (
          <OddsTile
            key={keyOf(s)}
            cell={cell}
            price={s}
            sides={sides}
            env={env}
            label="always"
            full
          />
        ))}
      </div>
      {notes.map((n) => (
        <p key={n.text} className="flex items-start gap-1.5 text-caption text-muted-foreground">
          {n === above ? null : <Info aria-hidden className="mt-[0.1875rem] h-3 w-3 shrink-0" />}
          {n.text}
        </p>
      ))}
      {mine && !own ? (
        <p className="text-caption text-muted-foreground" data-testid="odds-match-not-mine">
          {t("oddspage.mine.notHere")}
        </p>
      ) : null}
      {long ? (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          aria-expanded={all}
          data-testid="odds-match-all"
          className="tap-y relative inline-flex min-h-9 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {all ? t("oddspage.seeFewer") : t("oddspage.seeAll", { count: named.length })}
          <ChevronDown aria-hidden className={cn("h-3.5 w-3.5", all && "rotate-180")} />
        </button>
      ) : null}
      {houses > 1 && line.selections.length <= COMPARED ? (
        <details className="group/c">
          <summary
            className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 text-sm font-semibold text-primary [&::-webkit-details-marker]:hidden"
            data-testid="odds-compare-open"
          >
            {t("oddspage.compare.open", { count: houses })}
            <ChevronDown
              aria-hidden
              className="h-4 w-4 transition-transform group-open/c:rotate-180"
            />
          </summary>
          <CompareTable
            m={m}
            line={line}
            names={env.bookmakers}
            sides={sides}
            fixtureId={match.id}
          />
        </details>
      ) : null}
    </section>
  );
}

function Markets({
  match,
  market,
  period,
  mine,
}: {
  match: OddsMatch;
  market: string | null;
  period: string;
  mine: Places | null;
}) {
  const [q, setQ] = useState("");
  const book = useQuery(live.matchOddsBook(match.id));
  // PM-14-04 (FBI_MATRIX_ODDS): off, nothing changes; show, a note says what C-16 says; on, the markets with no price in force are left out.
  const matrix = useMatrixReading("odds", match.id);
  const shown = useMemo(
    () => bookWithMatrix(book.data?.data, matrix.availability, matrix.mode),
    [book.data, matrix.availability, matrix.mode],
  );
  const { home, away } = match;
  const view = useMemo(
    () => bookView(shown, { q, market, period, sides: { home: home.name, away: away.name } }),
    [shown, q, market, period, home.name, away.name],
  );
  const titleOf = useMemo(() => {
    const byKey = new Map<string, string>();
    for (const f of book.data?.data?.families ?? [])
      for (const m of f.markets) {
        const key = catalogTarget(m.info.key, m.period)?.key;
        if (key && !byKey.has(key)) byKey.set(key, marketNameOf(m.info));
      }
    return (key: string) => byKey.get(key) ?? null;
  }, [book.data]);
  const env = useMemo<TileEnv>(
    () => ({
      bookmakers: new Map(
        [...(book.data?.data?.bookmakers ?? []), ...(mine ? mineNames(mine) : [])].map((b) => [
          b.id,
          b.name,
        ]),
      ),
      now: Date.now(),
      moves: new Map(),
      version: 0,
    }),
    [book.data, mine],
  );
  if (book.isPending) return <LoadingBlock className="h-40" />;
  if (book.isError) return <ErrorState error={book.error} onRetry={() => void book.refetch()} />;
  if (!shown || shown.state === "none" || shown.families.length === 0)
    return <p className="text-sm text-muted-foreground">{t("oddspage.sheet.noBook")}</p>;
  const card = (entry: BookEntry) => (
    <MarketCard
      key={`${entry.market.info.key}-${entry.market.period}`}
      entry={entry}
      match={match}
      state={shown.state}
      env={env}
      mine={mine}
    />
  );
  return (
    <div className="space-y-3" data-testid="odds-match-markets">
      <MatrixNotes module="odds" fixtureId={match.id} subjectOf={(m) => titleOf(m.key)} />
      <label className="relative block">
        <span className="sr-only">{t("oddspage.sheet.search")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
        />
        <input
          type="search"
          value={q}
          maxLength={60}
          autoComplete="off"
          onChange={(e) => setQ(e.target.value)}
          placeholder={t("oddspage.sheet.search")}
          className={cn(fieldVariants(), "pl-9")}
          data-testid="odds-match-search"
        />
      </label>
      {view.lead.length + view.others.length === 0 ? (
        <p role="status" className="text-sm text-muted-foreground" data-testid="odds-match-none">
          {t("common.searchEmpty")}
        </p>
      ) : null}
      {view.lead.map(card)}
      {q.trim() ? (
        view.others.flatMap((f) => f.markets.map(card))
      ) : view.others.length > 0 ? (
        <div
          className="card-surface divide-y divide-border rounded-card"
          data-testid="odds-match-families"
        >
          {view.others.map((f) => (
            <details key={f.family} className="group/f">
              <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 px-3.5 py-2.5 [&::-webkit-details-marker]:hidden">
                <span className="min-w-0 flex-1 text-sm font-semibold">{familyName(f.family)}</span>
                <span className="numeric text-caption text-muted-foreground">
                  {t("oddspage.sheet.markets", { count: f.markets.length })}
                </span>
                <ChevronRight
                  aria-hidden
                  className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/f:rotate-90"
                />
              </summary>
              <div className="space-y-3 px-2.5 pb-3">{f.markets.map(card)}</div>
            </details>
          ))}
        </div>
      ) : null}
      <p className="text-caption text-muted-foreground">{t("oddspage.sheet.tapHelp")}</p>
    </div>
  );
}

/** One market's history: each selection in words - from where to where - with its line beside them. */
function MarketMoves({
  match,
  entry,
}: {
  match: OddsMatch;
  entry: { info: OddsBookMarket["info"]; period: string; line: string | null };
}) {
  const { info, period, line } = entry;
  const moves = API_ODDS_DATA.useMovement(match.id, { market: info.key, period, line }, true);
  const lines = useMemo(
    () => movementLines(moves.data).filter((l) => l.points.length > 0),
    [moves.data],
  );
  const extent = timeExtent(lines);
  if (moves.isPending) return <LoadingBlock className="h-40" />;
  if (moves.isError && !moves.data)
    return <ErrorState error={moves.error} onRetry={moves.refetch} />;
  if (moves.data && !moves.data.available)
    return <p className="text-sm text-muted-foreground">{t("oddspage.moves.none")}</p>;
  if (!extent) return <p className="text-sm text-muted-foreground">{t("oddspage.moves.empty")}</p>;
  const sides = { home: match.home.name, away: match.away.name };
  const titled = lines.map((l) => ({
    key: `${l.series.selection}|${l.series.line ?? ""}`,
    // the history has no player props (only the classic markets and the extracted types keep one)
    title: selectionLabel(info, { ...l.series, player: null }, line, sides, "full"),
    points: l.points,
  }));
  return (
    <Suspense fallback={<LoadingBlock className="h-56" />}>
      <MovementChart lines={titled} extent={extent} />
    </Suspense>
  );
}

function Moves({
  match,
  market,
  period,
  onMarket,
}: {
  match: OddsMatch;
  market: string | null;
  period: string;
  onMarket: (market: string) => void;
}) {
  const book = useQuery(live.matchOddsBook(match.id));
  const view = useMemo(
    () => bookView(book.data?.data, { market, period }),
    [book.data, market, period],
  );
  if (book.isPending) return <LoadingBlock className="h-40" />;
  if (book.isError) return <ErrorState error={book.error} onRetry={() => void book.refetch()} />;
  const on =
    view.lead.find((e) => e.market.info.key === market && e.market.period === period) ??
    view.lead[0];
  if (!on) return <p className="text-sm text-muted-foreground">{t("oddspage.moves.empty")}</p>;
  return (
    <div className="space-y-3">
      <ScrollStrip
        role="group"
        aria-label={t("oddspage.moves.market")}
        className="flex items-center gap-1.5 py-1"
      >
        {view.lead.map((e) => (
          <Chip
            key={`${e.market.info.key}-${e.market.period}`}
            on={e === on}
            onClick={() => onMarket(e.market.info.key)}
            testId="odds-moves-market"
          >
            {marketNameOf(e.market.info)}
          </Chip>
        ))}
      </ScrollStrip>
      <MarketMoves
        key={`${on.market.info.key}-${on.market.period}`}
        match={match}
        entry={{
          info: on.market.info,
          period: on.market.period,
          line: lineAt(on.market, null)?.line ?? null,
        }}
      />
      <p className="text-caption text-muted-foreground">{t("oddspage.moves.help")}</p>
    </div>
  );
}

export function MatchOdds({
  match,
  market,
  period = "FT",
  tab,
  onTab,
  onMarket,
  mine = null,
}: {
  match: OddsMatch;
  /** The market the reader came from: it goes first. */
  market: string | null;
  period?: string;
  tab: MatchTab;
  onTab: (tab: MatchTab) => void;
  onMarket: (market: string) => void;
  /** «Las mías» (UX-568): what the reader's houses and markets pay, in place of the best of all. */
  mine?: Places | null;
}) {
  return (
    <div className="space-y-4" data-testid="odds-match-body" data-tab={tab}>
      <Segmented<MatchTab>
        label={t("oddspage.tabs.label")}
        value={tab}
        onChange={onTab}
        full
        size="lg"
        testId="odds-match-tab"
        options={[
          { value: "odds", label: t("oddspage.tabs.odds") },
          { value: "moves", label: t("oddspage.tabs.moves") },
        ]}
      />
      {tab === "odds" ? (
        <Markets match={match} market={market} period={period} mine={mine} />
      ) : (
        <Moves match={match} market={market} period={period} onMarket={onMarket} />
      )}
    </div>
  );
}
