/**
 * AP-P08 (FBI_MARKETS_V3): one market of «Mercados» as a bookmaker lays it out. Folded, its name and period; open, its
 * selections in rows - «Más de 2,5 ··· 1,98», the bookmaker of the best price and how old it is under the name, the price
 * itself (the same SelectablePrice, so Mi parlay is called exactly as before) on the right -, «Comparar casas» a tap away and,
 * under the market, what PrediGol says in one line (marketMarks). No «Seguir» on the row: «Personalizar mercados» does it.
 */
import { useContext, useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import { t as t3 } from "./marketsV3Text";
import { fmtLine, toNumber } from "@/lib/i18n/format";
import { live } from "@/lib/api/v1/queries";
import { useStatsSwitches } from "@/lib/auth/AuthProvider";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Card } from "@/product/shared/States";
import type { Choose } from "./choose";
import {
  FEW_SELECTIONS,
  europeanIn,
  hiddenLines,
  hiddenSelections,
  type MarketView,
  type ViewRow,
} from "./marketCatalog";
import { marksOf, markLine, type MarkLine } from "./marketMarks";
import { present } from "@/lib/api/v1/types_intelligence";
import type { MarketMarks } from "@/lib/api/v1/types_stats";
import { Age, BooksTable } from "./MarketFold";
import { PriceRow } from "./prices";
import { MyBooksContext, myHouseOf } from "./myBooks";
import { MoreButton } from "./ui";

/** «Más de 2,5», «Valencia +0,5»: a selection of a row, with its line when the market has lines. */
function rowLabel(view: MarketView, selection: string, label: string, line: number | null): string {
  if (view.lines === "ou" && line !== null) return `${label} ${fmtLine(line)}`;
  if (view.lines === "ah" && line !== null) {
    return `${label} ${fmtLine(selection === "Away" ? -line : line, true)}`;
  }
  if (view.lines === "eh" && line !== null) return europeanIn(view, selection, line);
  return label;
}

/** PrediGol's probability of each selection of a row, from the marks the API already sends (`market_probs`): never computed here. */
type RowProbs = (
  selection: string,
  line: number | null,
) => { pct: number; preliminary: boolean } | null;

function probsOf(view: MarketView, marks: MarketMarks | null): RowProbs {
  if (!marks) return () => null;
  return (selection, line) => {
    const s = marks.selections.find((x) => {
      if (x.selection !== selection) return false;
      if (view.lines === null || line === null) return true;
      const at = view.lines === "ah" && x.selection === "Away" ? -x.line : x.line;
      return Math.abs(at - line) < 1e-6;
    });
    const model = s ? present(s.model) : null;
    return model ? { pct: model.pct, preliminary: model.calibration !== "calibrada" } : null;
  };
}

function Rows({
  view,
  rows,
  columns,
  choose,
  probs,
}: {
  view: MarketView;
  rows: ViewRow[];
  /** How many of the market's selections are on show (the first ones). */
  columns: number;
  choose: Choose | undefined;
  probs: RowProbs;
}) {
  // «Mis casas» (BE-132, P16): what the reader's houses pay beside each best price; nothing while FBI_MY_BOOKS is off
  const books = useContext(MyBooksContext);
  return (
    <>
      {rows.map((r) => (
        <li key={r.key} className="list-none" data-testid="market-row-group" data-line={r.line}>
          <ul className="m-0 p-0">
            {view.columns.slice(0, columns).map((c, i) => (
              <PriceRow
                key={c.selection}
                label={rowLabel(view, c.selection, c.label, r.line)}
                price={r.cells[i] ?? null}
                choose={choose}
                note={r.cells[i] ? <Age at={r.cells[i]?.capturedAt} /> : null}
                prob={probs(c.selection, r.line)}
                mine={
                  books ? myHouseOf(toNumber(r.cells[i]?.odds), r.houses?.[i], books.mine) : null
                }
              />
            ))}
          </ul>
        </li>
      ))}
    </>
  );
}

/**
 * «Más de 2,5: las casas le dan un 51 % · pasó en 7 de los últimos 20 partidos», with «Estimación preliminar» when the model is not
 * calibrated. PrediGol's own figure is beside each price since UX-502: here it was said twice (UX-505).
 */
export function MarksLine({ line }: { line: MarkLine }) {
  const parts = [
    line.houses !== null ? t3("marketsv3.houses", { pct: line.houses }) : null,
    line.history ? t3("marketsv3.history", { n: line.history.n, count: line.history.hits }) : null,
  ].filter((x): x is string => x !== null);
  return (
    <p
      className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground"
      data-testid="market-marks"
    >
      <span className="numeric">
        <span className="text-foreground-soft">{line.selection}:</span> {parts.join(" · ")}
      </span>
      {line.preliminary ? (
        <GlossaryTerm term="calibrated">
          <span className="rounded-full border border-border px-1.5 text-micro">
            {t3("marketsv3.preliminary")}
          </span>
        </GlossaryTerm>
      ) : null}
    </p>
  );
}

function useMarks(fixtureId: string): readonly MarketMarks[] | undefined {
  const { probs, owner } = useStatsSwitches();
  const q = useQuery({ ...live.matchMarketProbs(fixtureId, owner), enabled: probs });
  return q.data?.data.markets.items;
}

function markLineOf(view: MarketView, marks: readonly MarketMarks[] | undefined): MarkLine | null {
  if (!marks) return null;
  const labelOf = (selection: string, line: number | null) => {
    const col = view.columns.find((c) => c.selection === selection);
    return rowLabel(view, selection, col?.label ?? selection, line);
  };
  return markLine(view, marks, labelOf);
}

export function MarketFoldV3({
  view,
  fixtureId,
  choose,
  lookupReason = null,
  defaultOpen = false,
}: {
  view: MarketView;
  fixtureId: string;
  /** Why this market cannot go to Mi parlay, as a code of `stats.parlay.*` (what the server says); null: no motive known. */
  lookupReason?: string | null;
  /** What choosing a price saves or adds to the parlay (the markets the server settles only). */
  choose?: Choose | undefined;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const [allLines, setAllLines] = useState(false);
  const [books, setBooks] = useState(false);
  const bodyId = useId();
  const pick = view.parlay || view.catalogParlay ? choose : undefined;
  const allMarks = useMarks(fixtureId);
  const marks = markLineOf(view, allMarks);
  const probs = probsOf(view, allMarks ? marksOf(view, allMarks) : null);
  const more = hiddenLines(view);
  const moreSelections = hiddenSelections(view);
  const main = view.rows[view.main];
  const rows = allLines ? view.rows : main ? [main] : [];
  const bookCount = new Set(view.rows.flatMap((r) => r.books.map((b) => b.bookmaker))).size;
  return (
    <Card className="min-w-0" data-testid="market-fold" data-v3>
      <h3>
        <button
          type="button"
          data-fold-toggle
          aria-expanded={open}
          aria-controls={open ? bodyId : undefined}
          onClick={() => setOpen((v) => !v)}
          className="tap-y relative flex min-h-11 w-full items-center gap-2 rounded-md px-4 py-1 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <span className="min-w-0 flex-1 break-words font-display text-[0.95rem] font-semibold leading-tight tracking-tight">
            {view.title}
          </span>
          {view.period ? (
            <span className="shrink-0 rounded-full border border-border px-1.5 text-micro text-muted-foreground">
              {view.period}
            </span>
          ) : null}
          <ChevronDown
            aria-hidden
            className={cn(
              "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
              open && "rotate-180",
            )}
          />
        </button>
      </h3>
      {open ? (
        <div id={bodyId} className="px-4 pb-3">
          {view.catalogParlay ? (
            <p className="mb-1 text-micro text-subtle-foreground" data-testid="market-settles">
              {t(`stats.settlesWith.${view.catalogParlay}`)}
            </p>
          ) : null}
          <ul className="m-0 p-0" data-testid="market-rows">
            <Rows
              view={view}
              rows={rows}
              columns={moreSelections > 0 && !allLines ? FEW_SELECTIONS : view.columns.length}
              choose={pick}
              probs={probs}
            />
          </ul>
          {marks ? <MarksLine line={marks} /> : null}
          {view.parlay || view.catalogParlay ? null : (
            <p className="mt-1 text-micro text-subtle-foreground" data-testid="market-lookup">
              {t3("marketsv3.lookup")}
              {" · "}
              {translateOr(`stats.parlay.${lookupReason ?? ""}`, t3("marketsv3.lookupDefault"))}
            </p>
          )}
          <div className="mt-1 flex flex-wrap items-center gap-x-3">
            {more > 0 ? (
              <MoreButton expanded={allLines} onClick={() => setAllLines((v) => !v)}>
                {allLines
                  ? t("match.catalog.mainLineOnly")
                  : t("match.catalog.moreLines", { count: more })}
              </MoreButton>
            ) : null}
            {moreSelections > 0 ? (
              <MoreButton expanded={allLines} onClick={() => setAllLines((v) => !v)}>
                {allLines
                  ? t("match.catalog.likeliestOnly")
                  : t("match.catalog.moreScores", { count: moreSelections })}
              </MoreButton>
            ) : null}
            {bookCount > 0 ? (
              <MoreButton expanded={books} onClick={() => setBooks((v) => !v)}>
                {books ? t3("marketsv3.hideBooks") : t3("marketsv3.compare")}
              </MoreButton>
            ) : null}
          </div>
          {books && bookCount > 0 ? <BooksTable view={view} /> : null}
        </div>
      ) : null}
    </Card>
  );
}
