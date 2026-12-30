/**
 * One market of «Mercados» before kick-off, folded (plan Partidos y Match Center, F4b: M1-M4): its name, period and
 * bookmakers in a row that opens it; inside, the main line, «Ver N líneas más» and «Ver todas las casas». Every price says
 * its bookmaker and how old it is. A price of the five settled markets is chosen the Cuotas way (parlay, bookmark); a
 * catalogue market the server takes in Mi parlay (plan EA, EA-503) is chosen the same way, saying what it settles with; any
 * other market of the catalogue is shown only.
 */
import { useContext, useEffect, useId, useState, type ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { fmtLine, formatOdds, toNumber } from "@/lib/i18n/format";
import { formatDateTime, formatRelative } from "@/lib/time";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Card } from "@/product/shared/States";
import type { Choose } from "./choose";
import {
  hiddenLines,
  optionLabel,
  type BookLine,
  type MarketView,
  type ViewRow,
} from "./marketCatalog";
import type { MatchExchanges } from "@/lib/api/v1/types_exchanges";
import {
  GroupHeading,
  OWN_GROUND,
  OwnHeading,
  OwnName,
  TopMark,
  restHeading,
} from "@/product/houses/OwnRows";
import { apart, topOf } from "@/product/houses/places";
import { ExchangeNote, ExchangeRows } from "@/product/odds/ExchangeRows";
import { exchangeRows } from "@/product/odds/data/exchanges";
import { t as exchangeText } from "@/product/odds/exchangesText";
import { taxOf } from "./marketLink";
import { MyBooksContext } from "./myBooks";
import { PriceInline, PriceTile } from "./prices";
import { MoreButton } from "./ui";

/** «hace 12 min», with the exact time on hover. */
export function Age({ at }: { at: string | null | undefined }) {
  if (!at) return null;
  return (
    <span className="numeric whitespace-nowrap" title={formatDateTime(at)} data-testid="price-age">
      {formatRelative(at)}
    </span>
  );
}

function LineTag({ value, main }: { value: number; main: boolean }) {
  return (
    <span
      className={cn(
        "numeric w-10 shrink-0 text-xs",
        main ? "font-semibold text-primary" : "text-muted-foreground",
      )}
    >
      {fmtLine(value, true)}
    </span>
  );
}

/** One arrow and the first price, when a bookmaker moved since we first saw it. */
function Moved({ now, first }: { now: string; first: string }) {
  const a = toNumber(now);
  const b = toNumber(first);
  if (a === null || b === null || a === b) return null;
  const up = a > b;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return (
    <span
      className="numeric inline-flex items-center gap-0.5 text-micro text-subtle-foreground"
      title={
        up
          ? t("match.books.movedUp", { odds: formatOdds(first) })
          : t("match.books.movedDown", { odds: formatOdds(first) })
      }
    >
      <Icon aria-hidden className="h-3 w-3" />
      {formatOdds(first)}
    </span>
  );
}

/** The rows of a line market (over/under, handicap): the main one, or every one. */
function LinesTable({
  view,
  rows,
  choose,
}: {
  view: MarketView;
  rows: ViewRow[];
  choose: Choose | undefined;
}) {
  const mainKey = view.rows[view.main]?.key;
  // a total's line, or a European handicap's: one number for the whole row
  const byRow = view.lines === "ou" || view.lines === "eh";
  return (
    <table className="w-full table-fixed">
      <thead>
        <tr className="text-caption text-subtle-foreground">
          {byRow ? (
            <th scope="col" className="w-14 pb-1.5 text-left font-medium">
              <GlossaryTerm term="line">{t("match.markets.line")}</GlossaryTerm>
            </th>
          ) : null}
          {view.columns.map((c) => (
            <th key={c.selection} scope="col" className="pb-1.5 pr-2 text-left font-medium">
              <span className="block break-words leading-tight">{c.label}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-border/60">
        {rows.map((r) => {
          const isMain = r.key === mainKey;
          const line = r.line ?? 0;
          return (
            <tr
              key={r.key}
              className={cn(isMain && "bg-elevated/50")}
              title={isMain ? t("match.markets.mainLineHelp") : undefined}
            >
              {byRow ? (
                <th scope="row" className="py-2 pl-1 text-left font-normal">
                  <span className={cn("numeric text-sm", isMain && "font-semibold text-primary")}>
                    {fmtLine(line, view.lines === "eh")}
                  </span>
                  {isMain ? (
                    <span className="sr-only"> ({t("match.markets.mainLine")})</span>
                  ) : null}
                </th>
              ) : null}
              {view.columns.map((c, i) => {
                const price = r.cells[i] ?? null;
                return (
                  <td key={c.selection} className="py-2 pl-1 pr-2">
                    <PriceInline
                      price={price}
                      prefix={
                        byRow ? null : (
                          <LineTag value={c.selection === "Away" ? -line : line} main={isMain} />
                        )
                      }
                      choose={choose}
                      note={price ? <Age at={price.capturedAt} /> : null}
                    />
                  </td>
                );
              })}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** A market without lines: one tile per selection. */
function Tiles({ view, choose }: { view: MarketView; choose: Choose | undefined }) {
  const row = view.rows[0];
  const n = view.columns.length;
  return (
    <div className={cn("grid gap-2", n === 2 || n === 4 ? "grid-cols-2" : "grid-cols-3")}>
      {view.columns.map((c, i) => {
        const price = row?.cells[i] ?? null;
        const first = row?.notes?.[i] ?? null;
        return (
          <PriceTile
            key={c.selection}
            label={c.label}
            price={price}
            showBooks
            choose={choose}
            note={
              price ? (
                <span className="flex flex-col items-center">
                  <Age at={price.capturedAt} />
                  {first ? <span>{first}</span> : null}
                </span>
              ) : null
            }
          />
        );
      })}
    </div>
  );
}

/** With more options than these a table with one column each does not fit a phone: the houses are compared option by option (UX-524). */
const COLUMNS_THAT_FIT = 3;

const SELECT =
  "numeric h-8 min-w-0 rounded-md border border-border bg-background px-2 text-xs text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:h-11 pointer-coarse:px-3";

/**
 * A house's price: the figure, how it moved and how old it is. `top`: the best of the reader's own; beside theirs (`own`) the best of all goes
 * in a ring, as in Cuotas: in green too, a column had two best ones (UX-568).
 */
function BookCell({
  cell,
  top = false,
  own = false,
}: {
  cell: BookLine["cells"][number];
  top?: boolean;
  own?: boolean;
}) {
  if (!cell) return <span className="text-subtle-foreground">—</span>;
  return (
    <span className="inline-flex flex-col items-end">
      <span
        className={cn(
          "numeric",
          (cell.best || top) && "font-bold",
          (top || (cell.best && !own)) && "text-primary",
          cell.best && own && "-mr-1 rounded px-1 ring-1 ring-primary/60",
        )}
      >
        {formatOdds(cell.odds)}
        <TopMark best={cell.best} top={top} />
      </span>
      {cell.firstSeen ? <Moved now={cell.odds} first={cell.firstSeen} /> : null}
      {cell.since ? (
        <span className="text-micro text-subtle-foreground">
          <Age at={cell.since} />
        </span>
      ) : null}
    </span>
  );
}

/** Every bookmaker's price of a market, the best in gold: one line at a time for a total or a handicap, one option at a time when they are many. */
export function BooksTable({
  view,
  exchanges = null,
}: {
  view: MarketView;
  /** What the exchanges pay in this match, under the houses (UX-546); without it, the houses alone. */
  exchanges?: MatchExchanges | null;
}) {
  const [rowKey, setRowKey] = useState<string>(view.rows[view.main]?.key ?? "");
  const [option, setOption] = useState(0);
  const row = view.rows.find((r) => r.key === rowKey) ?? view.rows[view.main];
  const table: BookLine[] = row?.books ?? [];
  const many = view.columns.length > COLUMNS_THAT_FIT;
  const columns = many ? view.columns.slice(option, option + 1) : view.columns;
  const from = many ? option : 0;
  const price = (r: BookLine) => toNumber(r.cells[option]?.odds) ?? 0;
  const lines = many
    ? table.filter((r) => r.cells[option]).sort((a, b) => price(b) - price(a))
    : table;
  const tax = taxOf(view);
  const others = tax ? exchangeRows(exchanges, { ...tax, line: row?.line ?? null }, columns) : [];
  // the reader's houses and markets first (UX-568): the row's houses say the number of each name
  const places = useContext(MyBooksContext)?.places ?? null;
  const ids = new Map((row?.houses ?? []).flatMap((h) => (h ?? []).map((x) => [x.name, x.id])));
  const split = apart(places, lines, others, (r, my) => my.ids.get(ids.get(r.bookmaker) ?? 0));
  const own = split.own.map((l) => ({
    key: l.place.key,
    name: l.place.name,
    kind: l.market?.kind ?? null,
    cells: columns.map((_, i): BookLine["cells"][number] => {
      if (l.house !== null) return l.house.cells[from + i] ?? null;
      const odds = l.market.cells[i] ?? null;
      return odds === null ? null : { odds, since: null, firstSeen: null, best: false };
    }),
  }));
  const tops = topOf(
    own.map((r) => r.cells.map((c) => c?.odds ?? null)),
    columns.length,
  );
  const head = "max-w-[9rem] break-words px-2 py-1.5 text-left font-normal";
  return (
    <div className="mt-2 space-y-2" data-testid="books-panel">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 empty:hidden">
        {view.lines !== null && view.rows.length > 1 ? (
          <label className="flex items-center gap-2 text-caption text-muted-foreground">
            {t("match.books.lineLabel")}
            <select
              value={row?.key ?? ""}
              onChange={(e) => setRowKey(e.target.value)}
              className={SELECT}
            >
              {view.rows.map((r) => (
                <option key={r.key} value={r.key}>
                  {fmtLine(r.line ?? 0, view.lines !== "ou")}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        {many ? (
          <label className="flex min-w-0 items-center gap-2 text-caption text-muted-foreground">
            {t(view.scores ? "match.books.scoreLabel" : "match.books.optionLabel")}
            <select
              value={option}
              onChange={(e) => setOption(Number(e.target.value))}
              className={SELECT}
            >
              {view.columns.map((c, i) => (
                <option key={c.selection} value={i}>
                  {optionLabel(view, c, row?.line ?? null)}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      {/* the ground of the reader's rows goes a little past the words, which stay in line with the rest of the card */}
      <div className="relative -mx-2 overflow-x-auto">
        <table className="w-full min-w-0 text-xs">
          <thead>
            <tr className="text-caption text-subtle-foreground">
              <th scope="col" className="px-2 pb-1 text-left font-medium">
                {t("match.books.bookmaker")}
              </th>
              {columns.map((c) => (
                <th
                  key={c.selection}
                  scope="col"
                  className="pb-1 pl-2 text-right font-medium last:pr-2"
                >
                  <span className="block break-words leading-tight">
                    {many ? optionLabel(view, c, row?.line ?? null) : c.label}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          {places ? (
            <tbody className="divide-y divide-border/50" data-testid="books-own">
              <OwnHeading columns={columns.length + 1} className={head} none={own.length === 0} />
              {own.map((r) => (
                <tr key={r.key} className={OWN_GROUND}>
                  <th scope="row" className={head}>
                    <OwnName
                      name={r.name}
                      kind={r.kind ? exchangeText(`exchanges.kind.${r.kind}`) : null}
                    />
                  </th>
                  {columns.map((c, i) => (
                    <td key={c.selection} className="py-1.5 pl-2 text-right last:pr-2">
                      <BookCell
                        cell={r.cells[i] ?? null}
                        top={(toNumber(r.cells[i]?.odds) ?? 0) === tops[i]}
                        own
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          ) : null}
          <tbody className="divide-y divide-border/50">
            {places && split.houses.length > 0 ? (
              <GroupHeading columns={columns.length + 1} className={head}>
                {restHeading()}
              </GroupHeading>
            ) : null}
            {split.houses.map((r) => (
              <tr key={r.bookmaker}>
                <th scope="row" className={head}>
                  {r.bookmaker}
                </th>
                {columns.map((c, i) => (
                  <td key={c.selection} className="py-1.5 pl-2 text-right last:pr-2">
                    <BookCell cell={r.cells[from + i] ?? null} own={places !== null} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
          <ExchangeRows
            rows={split.markets}
            columns={columns.length + 1}
            head={head}
            cell="py-1.5 pl-2 text-right last:pr-2"
          />
        </table>
      </div>
      <ExchangeNote rows={others} />
    </div>
  );
}

export function MarketFold({
  view,
  choose,
  defaultOpen = false,
  follow,
}: {
  view: MarketView;
  /** «Seguir» beside the market (drawn by the page: it reads the reader's account): the classic five or a catalogue market. */
  follow?: ReactNode;
  /** Before kick-off: what choosing a price saves or adds to the parlay (the five settled markets only). */
  choose?: Choose | undefined;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  // A market that becomes the first one (the reader switched to «sus mercados primero» or back) opens as the first one
  // does on arrival; one the reader opened stays open (UX-139: the first market of the new order was folded shut).
  useEffect(() => {
    if (defaultOpen) setOpen(true);
  }, [defaultOpen]);
  const [allLines, setAllLines] = useState(false);
  const [books, setBooks] = useState(false);
  const bodyId = useId();
  const pick = view.parlay || view.catalogParlay ? choose : undefined;
  const more = hiddenLines(view);
  const main = view.rows[view.main];
  const rows = allLines ? view.rows : main ? [main] : [];
  const bookCount = new Set(view.rows.flatMap((r) => r.books.map((b) => b.bookmaker))).size;
  let body: ReactNode = null;
  if (open) {
    body = (
      <div id={bodyId} className="px-4 pb-4 pt-1">
        {view.catalogParlay ? (
          <p className="mb-2 text-micro text-subtle-foreground" data-testid="market-settles">
            {t(`stats.settlesWith.${view.catalogParlay}`)}
          </p>
        ) : null}
        {view.lines === null ? (
          <Tiles view={view} choose={pick} />
        ) : (
          <LinesTable view={view} rows={rows} choose={pick} />
        )}
        {more > 0 || bookCount > 0 ? (
          <div className="mt-1 flex flex-wrap items-center gap-x-3">
            {more > 0 ? (
              <MoreButton expanded={allLines} onClick={() => setAllLines((v) => !v)}>
                {allLines
                  ? t("match.catalog.mainLineOnly")
                  : t("match.catalog.moreLines", { count: more })}
              </MoreButton>
            ) : null}
            {bookCount > 0 ? (
              <MoreButton expanded={books} onClick={() => setBooks((v) => !v)}>
                {books ? t("match.books.hide") : t("match.books.show", { count: bookCount })}
              </MoreButton>
            ) : null}
          </div>
        ) : null}
        {books && bookCount > 0 ? <BooksTable view={view} /> : null}
      </div>
    );
  }
  return (
    <Card className="min-w-0" data-testid="market-fold">
      <div className="flex min-h-11 items-center gap-2 px-4 py-1">
        <h3 className="min-w-0 flex-1">
          <button
            type="button"
            data-fold-toggle
            aria-expanded={open}
            aria-controls={open ? bodyId : undefined}
            onClick={() => setOpen((v) => !v)}
            className="tap-y relative flex min-h-11 w-full items-center gap-2 rounded-md text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            <ChevronDown
              aria-hidden
              className={cn(
                "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
                !open && "-rotate-90",
              )}
            />
            <span className="min-w-0 break-words font-display text-[0.95rem] font-semibold leading-tight tracking-tight">
              {view.title}
            </span>
            {view.period ? (
              <span className="shrink-0 rounded-full border border-border px-1.5 text-micro text-muted-foreground">
                {view.period}
              </span>
            ) : null}
          </button>
        </h3>
        {follow}
        <span className="shrink-0 text-caption text-subtle-foreground">
          {t("match.markets.books", { count: view.books })}
        </span>
      </div>
      {body}
    </Card>
  );
}
