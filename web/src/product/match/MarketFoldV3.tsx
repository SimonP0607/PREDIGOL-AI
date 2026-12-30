/**
 * AP-P08 (FBI_MARKETS_V3): one market of «Mercados» as a bookmaker lays it out. Folded, its name and period; open, its
 * selections in rows - «Más de 2,5 ··· 1,98», the bookmaker of the best price and how old it is under the name, the price
 * itself (the same SelectablePrice, so Mi parlay is called exactly as before) on the right -, «Comparar casas» a tap away and,
 * under the market, what PrediGol says in one line (marketMarks). No «Seguir» on the row: «Personalizar mercados» does it.
 *
 * UX-524: the same bet for the match, for each team and for each half is one card, and inside it the reader says whose and which half; the
 * exact scores stand in three columns, by who wins with them.
 */
import { useContext, useId, useState } from "react";
import { ChevronDown } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import { t as t3 } from "./marketsV3Text";
import { formatOdds, toNumber } from "@/lib/i18n/format";
import { live } from "@/lib/api/v1/queries";
import { useStatsSwitches } from "@/lib/auth/AuthProvider";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { useExchanges } from "@/product/odds/ExchangeRows";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { ChipGroup } from "@/product/picks/Controls";
import { Card } from "@/product/shared/States";
import type { Choose } from "./choose";
import {
  FEW_SCORES,
  hiddenLines,
  hiddenScores,
  optionLabel,
  scoreColumns,
  type MarketView,
  type ScoreSide,
  type ViewRow,
} from "./marketCatalog";
import { partsOf, viewAt } from "./marketGroups";
import { marksOf, markLine, probText, type MarkLine } from "./marketMarks";
import { present } from "@/lib/api/v1/types_intelligence";
import type { MarketMarks } from "@/lib/api/v1/types_stats";
import { Age, BooksTable } from "./MarketFold";
import { PriceRow } from "./prices";
import { housesAt, MyBooksContext, myHouseOf } from "./myBooks";
import { MoreButton } from "./ui";

type Sides = { home: string; away: string };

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
  choose,
  probs,
}: {
  view: MarketView;
  rows: ViewRow[];
  choose: Choose | undefined;
  probs: RowProbs;
}) {
  // «Mis casas» (BE-132, P16): what the reader's houses pay beside each best price; nothing while FBI_MY_BOOKS is off
  const books = useContext(MyBooksContext);
  const paid = rows.map((r) => (books ? housesAt(view, r, books) : []));
  return (
    <>
      {rows.map((r, n) => (
        <li
          key={r.key}
          // a line's selections belong together: a stronger rule before the next line's
          className={cn("list-none", n > 0 && "border-t border-border-strong")}
          data-testid="market-row-group"
          data-line={r.line}
        >
          <ul className="m-0 p-0">
            {view.columns.map((c, i) => (
              <PriceRow
                key={c.selection}
                label={optionLabel(view, c, r.line)}
                price={r.cells[i] ?? null}
                choose={choose}
                note={r.cells[i] ? <Age at={r.cells[i]?.capturedAt} /> : null}
                prob={probs(c.selection, r.line)}
                mine={
                  books ? myHouseOf(toNumber(r.cells[i]?.odds), paid[n]?.[i], books.mine) : null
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
 * The exact scores as a house lays them out: the home side wins, a draw, the visitors win; in each column the likeliest first, with
 * PrediGol's probability under the score. A list of fifty rows was 2,500 px of phone (UX-524).
 */
function ScoreGrid({
  view,
  sides,
  all,
  choose,
  probs,
}: {
  view: MarketView;
  sides: Sides;
  /** Every score, or the likeliest of each column. */
  all: boolean;
  choose: Choose | undefined;
  probs: RowProbs;
}) {
  const row = view.rows[0];
  const head: Record<ScoreSide, string> = {
    home: t3("marketsv3.scoreWins", { team: sides.home }),
    draw: t("common.draw"),
    away: t3("marketsv3.scoreWins", { team: sides.away }),
  };
  return (
    <div className="grid grid-cols-3 gap-x-2" data-testid="score-grid">
      {scoreColumns(view, (selection) => probs(selection, null)?.pct ?? null).map(
        ({ side, scores }) => (
          // the heads take the height of the tallest, so the three lists start together
          <div key={side} className="row-span-2 grid min-w-0 grid-rows-subgrid gap-y-1.5">
            <h4 className="self-end break-words text-caption font-medium leading-tight text-muted-foreground">
              {head[side]}
            </h4>
            <ul className="m-0 flex flex-col gap-1.5 p-0">
              {scores.slice(0, all ? scores.length : FEW_SCORES).map(({ at, column }) => {
                const price = row?.cells[at] ?? null;
                const prob = probs(column.selection, null);
                return (
                  <li
                    key={column.selection}
                    className="flex min-h-11 list-none flex-wrap items-center justify-between gap-x-1 rounded-lg border border-border bg-elevated/40 px-2 py-1"
                  >
                    <span className="flex flex-col leading-tight">
                      <span className="numeric whitespace-nowrap text-sm font-semibold">
                        {column.label}
                      </span>
                      {prob ? (
                        <span
                          className="numeric whitespace-nowrap text-micro text-subtle-foreground"
                          data-testid="row-prob"
                        >
                          <span className="sr-only">{t("match.prices.probLabel")}: </span>
                          {probText(prob.pct)}
                          {prob.preliminary ? "*" : ""}
                        </span>
                      ) : null}
                    </span>
                    {price ? (
                      choose ? (
                        <SelectablePrice sel={choose(price)} />
                      ) : (
                        <span className="numeric whitespace-nowrap text-sm font-bold">
                          {formatOdds(price.odds)}
                        </span>
                      )
                    ) : (
                      <span className="numeric text-sm text-subtle-foreground">—</span>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ),
      )}
    </div>
  );
}

/** Whose count and which half, when the houses price the bet for more than one. */
function Parts({
  views,
  view,
  sides,
  onPick,
}: {
  views: readonly MarketView[];
  view: MarketView;
  sides: Sides;
  onPick: (view: MarketView) => void;
}) {
  const { subjects, spans } = partsOf(views);
  if (subjects.length < 2 && spans.length < 2) return null;
  const who = (subject: string) =>
    subject === "home" ? sides.home : subject === "away" ? sides.away : t3("marketsv3.part.both");
  return (
    <div className="mb-2 flex flex-wrap gap-x-4 gap-y-2" data-testid="market-parts">
      {spans.length > 1 ? (
        <ChipGroup
          quiet
          label={t3("marketsv3.part.when")}
          value={view.span ?? ""}
          options={spans.map((span) => ({ value: span, label: t3(`marketsv3.part.${span}`) }))}
          onChange={(span) => onPick(viewAt(views, { span }, view))}
        />
      ) : null}
      {subjects.length > 1 ? (
        <ChipGroup
          quiet
          label={t3("marketsv3.part.who")}
          value={view.subject ?? ""}
          options={subjects.map((subject) => ({ value: subject, label: who(subject) }))}
          onChange={(subject) => onPick(viewAt(views, { subject }, view))}
        />
      ) : null}
    </div>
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
  const labelOf = (selection: string, line: number | null) =>
    optionLabel(
      view,
      view.columns.find((c) => c.selection === selection) ?? { selection, label: selection },
      line,
    );
  return markLine(view, marks, labelOf);
}

/** «Comparar casas»: what each house pays and, under them, the places where people bet with each other (UX-546). */
function Compared({ view, fixtureId }: { view: MarketView; fixtureId: string }) {
  return <BooksTable view={view} exchanges={useExchanges(fixtureId)} />;
}

/** One market open: its prices, what PrediGol says of it, and what is behind (more lines, more scores, every house). */
function MarketBody({
  view,
  fixtureId,
  sides,
  lookupReason,
  choose,
}: {
  view: MarketView;
  fixtureId: string;
  sides: Sides;
  lookupReason: string | null;
  choose: Choose | undefined;
}) {
  const [allLines, setAllLines] = useState(false);
  const [books, setBooks] = useState(false);
  const pick = view.parlay || view.catalogParlay ? choose : undefined;
  const allMarks = useMarks(fixtureId);
  const marks = markLineOf(view, allMarks);
  const probs = probsOf(view, allMarks ? marksOf(view, allMarks) : null);
  const more = hiddenLines(view);
  const moreScores = hiddenScores(view);
  const main = view.rows[view.main];
  const rows = allLines ? view.rows : main ? [main] : [];
  const bookCount = new Set(view.rows.flatMap((r) => r.books.map((b) => b.bookmaker))).size;
  return (
    <>
      {view.catalogParlay ? (
        <p className="mb-1 text-micro text-subtle-foreground" data-testid="market-settles">
          {t(`stats.settlesWith.${view.catalogParlay}`)}
        </p>
      ) : null}
      {view.scores ? (
        <ScoreGrid view={view} sides={sides} all={allLines} choose={pick} probs={probs} />
      ) : (
        <ul className="m-0 p-0" data-testid="market-rows">
          <Rows view={view} rows={rows} choose={pick} probs={probs} />
        </ul>
      )}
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
        {moreScores > 0 ? (
          <MoreButton expanded={allLines} onClick={() => setAllLines((v) => !v)}>
            {allLines
              ? t("match.catalog.likeliestOnly")
              : t("match.catalog.moreScores", { count: moreScores })}
          </MoreButton>
        ) : null}
        {bookCount > 0 ? (
          <MoreButton expanded={books} onClick={() => setBooks((v) => !v)}>
            {books ? t3("marketsv3.hideBooks") : t3("marketsv3.compare")}
          </MoreButton>
        ) : null}
      </div>
      {books && bookCount > 0 ? <Compared view={view} fixtureId={fixtureId} /> : null}
    </>
  );
}

export function MarketFoldV3({
  views,
  title,
  fixtureId,
  sides,
  chooseFor,
  reasonFor,
  start,
  defaultOpen = false,
}: {
  /** The same bet for the match, each team and each half (`groupMarkets`), the one shown first at the head. */
  views: readonly MarketView[];
  title: string;
  fixtureId: string;
  sides: Sides;
  /** What choosing a price of a market saves or adds to the parlay (the markets the server settles only). */
  chooseFor?: ((view: MarketView) => Choose | undefined) | undefined;
  /** Why a market cannot go to Mi parlay, as a code of `stats.parlay.*` (what the server says); null: no motive known. */
  reasonFor?: ((view: MarketView) => string | null) | undefined;
  /** The key of the market a link names: the one on show when the card opens. */
  start?: string | undefined;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const [at, setAt] = useState<string | undefined>(start);
  const bodyId = useId();
  const view = views.find((v) => v.id === at || (v.key !== "" && v.key === at)) ?? views[0];
  if (!view) return null;
  // a market of one half alone says which; that it is of the whole match goes without saying
  const span = views.length === 1 && view.span !== "FT" ? view.period : null;
  return (
    <Card
      className="min-w-0"
      data-testid="market-fold"
      data-v3
      data-parlay={view.parlay ?? undefined}
    >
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
            {title}
          </span>
          {span ? (
            <span className="shrink-0 rounded-full border border-border px-1.5 text-micro text-muted-foreground">
              {span}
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
          <Parts views={views} view={view} sides={sides} onPick={(v) => setAt(v.id)} />
          {/* another team or half is another market: its lines and its houses start folded */}
          <MarketBody
            key={view.id}
            view={view}
            fixtureId={fixtureId}
            sides={sides}
            lookupReason={reasonFor?.(view) ?? null}
            choose={chooseFor?.(view)}
          />
        </div>
      ) : null}
    </Card>
  );
}
