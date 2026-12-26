/**
 * What the reader's finished picks add up to (plan UX, B5, section 30; in plain words since UX-512). Under a filter, how many and how they
 * ended, and - only from the sample the plan asks (25 settled picks) - the units, the return with how far luck moves it and the hit rate.
 * And, one tap away here and in «Cómo vas», the same by kind of bet, league and odds range, each row with its own sample, with whether he
 * takes better or worse odds than the fair ones (clv-v1). All of it is the server's (GET /me/picks/summary), on the same filter as the
 * list and the file: never a figure over part of the records.
 */
import type { ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { CompetitionName } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { fmtInt, fmtPct, toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import type { PicksSummary, PicksTally } from "@/lib/api/v1/types_mypicks";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Card } from "@/product/shared/States";
import { marketName } from "@/product/shared/markets";
import { Units } from "./Badges";
import { bandLabel, countsText, signedPct } from "./picksText";
import { sampleLine } from "./sample";

function Figure({
  label,
  value,
  testId,
  tone,
}: {
  label: ReactNode;
  value: ReactNode;
  testId: string;
  tone?: string | undefined;
}) {
  return (
    <div className="min-w-0">
      <dt className="text-caption leading-tight text-muted-foreground">{label}</dt>
      <dd className={cn("numeric mt-1 text-base font-semibold", tone)} data-testid={testId}>
        {value}
      </dd>
    </div>
  );
}

function toneOf(value: string | null): string | undefined {
  const n = toNumber(value);
  if (n === null || n === 0) return undefined;
  return n > 0 ? "text-positive" : "text-negative";
}

function TallyBlock({ s }: { s: PicksSummary }) {
  const x = s.tally;
  // the ones still to play are in «Por jugar», not among these
  const over = x.total - x.pending;
  return (
    <div className="space-y-3">
      <p className="text-sm" data-testid="mypicks-summary-counts">
        <span className="font-semibold">
          {t("records.mine.summary.total", { count: over, n: fmtInt(over) })}
        </span>{" "}
        <span className="text-muted-foreground">{countsText(x)}</span>
      </p>
      {x.sample === "counts_only" ? null : (
        <dl className="grid grid-cols-[auto_auto_auto] justify-between gap-3 sm:grid-cols-3">
          <Figure
            label={<GlossaryTerm term="units">{t("records.mine.summary.units")}</GlossaryTerm>}
            value={<Units value={x.units} className="text-base" />}
            testId="mypicks-summary-units"
          />
          <Figure
            label={<GlossaryTerm term="roi">{t("records.mine.summary.roi")}</GlossaryTerm>}
            value={signedPct(x.roi)}
            tone={toneOf(x.roi)}
            testId="mypicks-summary-roi"
          />
          <Figure
            label={t("records.mine.summary.hitRate")}
            value={fmtPct(x.hit_rate, 0)}
            testId="mypicks-summary-hit-rate"
          />
        </dl>
      )}
      {x.settled > 0 ? (
        <p
          className="text-caption text-muted-foreground"
          data-testid="mypicks-summary-sample"
          data-sample={x.sample}
        >
          {sampleLine({
            n: x.settled,
            margin: toNumber(x.margin),
            min: s.min_sample,
            conclusive: s.conclusive,
          })}
        </p>
      ) : null}
    </div>
  );
}

/** Whether he takes better odds than the fair ones at kick-off; nothing until a match of his with that reference has begun. */
function YourOdds({ s }: { s: PicksSummary }) {
  const lv = s.line_value;
  if (lv.n === 0) return null;
  const mean = toNumber(lv.mean);
  return (
    <div className="space-y-1" data-testid="mypicks-summary-line-value">
      <h4 className="text-sm font-semibold">
        <GlossaryTerm term="lineValue">{t("records.mine.summary.odds.title")}</GlossaryTerm>
      </h4>
      <p className="text-sm text-muted-foreground">
        {mean === null
          ? t("records.mine.summary.odds.small", { min: fmtInt(s.min_sample), n: fmtInt(lv.n) })
          : t(`records.mine.summary.odds.${mean < 0 ? "worse" : "better"}`, {
              pct: fmtPct(Math.abs(mean), 1),
              positive: fmtInt(Math.round((toNumber(lv.positive) ?? 0) * 100)),
            })}
      </p>
      {mean === null ? null : (
        <p className="text-caption text-subtle-foreground">{t("records.mine.summary.odds.how")}</p>
      )}
    </div>
  );
}

function BreakdownRow({ label, x, testId }: { label: ReactNode; x: PicksTally; testId: string }) {
  const won = x.won + x.half_won;
  const decided = won + x.lost + x.half_lost;
  const back = x.push + x.void;
  return (
    <li
      className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 py-2"
      data-testid={testId}
      data-sample={x.sample}
    >
      <span className="min-w-0 break-words text-sm font-medium">{label}</span>
      <span className="numeric text-caption text-muted-foreground">
        {decided > 0
          ? t("records.mine.how.won", { count: decided, won: fmtInt(won), total: fmtInt(decided) })
          : t("records.mine.how.back", { count: back })}
        {x.sample === "counts_only" ? null : (
          <>
            {" · "}
            <Units value={x.units} className="text-caption" />
            {" · "}
            <span className={toneOf(x.roi)}>
              {t("records.mine.summary.rowRoi", { roi: signedPct(x.roi) })}
            </span>
          </>
        )}
      </span>
    </li>
  );
}

function Rows({ title, testId, children }: { title: string; testId: string; children: ReactNode }) {
  return (
    <section>
      <h4 className="text-caption font-semibold text-muted-foreground">{title}</h4>
      <ul className="divide-y divide-border/60" data-testid={testId}>
        {children}
      </ul>
    </section>
  );
}

/** The rows with something finished in them: one with only matches still to play has nothing to count yet. */
const finished = <T extends PicksTally>(rows: readonly T[]) =>
  rows.filter((r) => r.total > r.pending);

/** The same results by kind of bet, league and odds range, and whether his odds were good ones. */
export function PicksDetail({ s }: { s: PicksSummary }) {
  return (
    <div className="@container space-y-4">
      <div className="grid gap-4 @2xl:grid-cols-2">
        <Rows title={t("records.mine.summary.byMarket")} testId="mypicks-breakdown-markets">
          {finished(s.markets).map((m) => (
            <BreakdownRow
              key={m.market}
              label={marketName(m.market)}
              x={m}
              testId="mypicks-breakdown-market"
            />
          ))}
        </Rows>
        <Rows
          title={t("records.mine.summary.byCompetition")}
          testId="mypicks-breakdown-competitions"
        >
          {finished(s.competitions).map((c) => (
            <BreakdownRow
              key={c.competition.id}
              label={<CompetitionName competition={c.competition} />}
              x={c}
              testId="mypicks-breakdown-competition"
            />
          ))}
        </Rows>
        <Rows title={t("records.mine.summary.byBand")} testId="mypicks-breakdown-bands">
          {finished(s.bands).map((b) => (
            <BreakdownRow
              key={b.band}
              label={<span className="numeric">{bandLabel(b.band)}</span>}
              x={b}
              testId="mypicks-breakdown-band"
            />
          ))}
        </Rows>
        <YourOdds s={s} />
      </div>
      <p className="text-caption text-subtle-foreground">
        {t("records.mine.summary.breakdownNote", { min: fmtInt(s.min_sample) })}
      </p>
    </div>
  );
}

/** «Ver por mercado, liga y cuota»: closed until the reader asks; `onOpen` says when, for who has to go and get it. */
export function PicksDetailFold({
  children,
  onOpen,
}: {
  children: ReactNode;
  onOpen?: ((open: boolean) => void) | undefined;
}) {
  return (
    <details
      className="group/b"
      data-testid="mypicks-breakdown"
      onToggle={(e) => onOpen?.((e.currentTarget as HTMLDetailsElement).open)}
    >
      <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        {t("records.mine.summary.breakdown")}
        <ChevronDown aria-hidden className="h-4 w-4 transition-transform group-open/b:rotate-180" />
      </summary>
      <div className="pt-1">{children}</div>
    </details>
  );
}

/** Over the list of the finished picks once a filter narrows it: what those add up to. */
export function PicksSummaryBlock({
  summary,
  busy,
}: {
  summary: PicksSummary;
  busy?: boolean | undefined;
}) {
  return (
    <Card
      className={cn("space-y-3 p-4 transition-opacity sm:p-5", busy && "opacity-70")}
      as="section"
    >
      <h3 className="text-sm font-semibold" data-testid="mypicks-summary">
        {t("records.mine.summary.filtered")}
      </h3>
      <TallyBlock s={summary} />
      {summary.tally.total > summary.tally.pending ? (
        <PicksDetailFold>
          <PicksDetail s={summary} />
        </PicksDetailFold>
      ) : null}
    </Card>
  );
}
