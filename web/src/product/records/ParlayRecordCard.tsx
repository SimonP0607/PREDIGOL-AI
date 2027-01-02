/**
 * PrediGol's parlay of the day or over several days, as recorded: built once from the legs worth combining, frozen, followed to the end
 * (READY -> ACTIVE -> WON / LOST / VOID / PARTIAL_VOID). Its name and how it is going, with its total odds; each selection, always in view,
 * with why it is there; and how likely it is that all of them are right. One over several days goes by days and says how far it is.
 */
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { formatDate, formatRelative } from "@/lib/time";
import type { ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { LegRow } from "@/product/parlays/LegRow";
import { viewOfRecord } from "@/product/parlays/legs";
import { PARLAY_ICON, parlayTitle } from "@/product/parlays/parlayText";
import { EvaluationBadge, ParlayOutcomeBadge, Units } from "./Badges";
import { CorrectionNote } from "./CorrectionNote";
import { dayRange, groupByDay } from "./parlayDays";
import { LegBars, legTally } from "./parlayHistory";

/** A parlay that has reached its end. */
export function isSettled(status: string): boolean {
  return ["WON", "LOST", "VOID", "PARTIAL_VOID"].includes(status);
}

/** «3 selecciones», and for one over several days, from which to which; «de un mismo partido» when they are two things of one (IA-726). */
export function scopeOf(parlay: ParlayRecord, kind: RecordKind): string {
  const count = t("parlays.legs", { count: parlay.legs.length });
  if (parlay.reading?.size === "dos_cosas") return `${count} ${t("parlays.reading.oneMatch")}`;
  const span = kind === "multiday" ? dayRange(groupByDay(parlay.legs)) : null;
  return span ? `${count} · ${span}` : count;
}

/** «1 de 3 acertadas · termina el dom, 28 dic»: how far it is, once it has begun. */
function goneText(parlay: ParlayRecord, kind: RecordKind): string {
  const { won, total, open } = legTally(parlay);
  const last = parlay.legs.map((l) => l.match.kickoff_at).sort();
  const ends = last[last.length - 1];
  return [
    t("records.mine.open.hit", { won, total }),
    kind === "multiday" && open > 0 && ends
      ? t("records.parlay.ends", { day: formatDate(ends) })
      : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function Legs({ legs }: { legs: ParlayRecord["legs"] }) {
  return (
    <ol aria-label={t("parlays.legsList")} className="divide-y divide-gold/15">
      {legs.map((leg) => (
        <LegRow key={leg.leg_no} leg={viewOfRecord(leg)} />
      ))}
    </ol>
  );
}

export function ParlayRecordCard({
  kind,
  parlay,
  evaluation = false,
  className,
  chance,
  notes,
  footer,
}: {
  kind: RecordKind;
  parlay: ParlayRecord;
  evaluation?: boolean;
  className?: string | undefined;
  /** What else is known of how likely it is that all of them are right, under PrediGol's own figure. */
  chance?: ReactNode;
  /** What it says of itself before and after it ends, under how likely it is. */
  notes?: ReactNode;
  footer?: ReactNode;
}) {
  const title = parlayTitle(kind);
  const Icon = PARLAY_ICON[kind];
  const p = toNumber(parlay.p_all_low);
  const at = parlay.settled_at ?? parlay.ready_at;
  const begun = parlay.legs.some((l) => l.status !== "PENDING");
  const over = isSettled(parlay.status);
  return (
    <article
      aria-label={title}
      data-testid={`parlay-record-${kind}`}
      data-status={parlay.status}
      className={cn(
        // «Noche de partido» (plan maestro UX/UI 2026, PR-13): a parlay PrediGol built, on the gold card; an evaluation record is
        // never dressed as PrediGol's recommendation (auditoría correctiva, regla 7)
        "flex flex-col overflow-hidden rounded-feature",
        evaluation ? "card-surface" : "surface-gold hairline-gold",
        className,
      )}
    >
      <header className="flex items-start justify-between gap-3 px-4 pb-3 pt-4 sm:px-5">
        <div className="min-w-0 space-y-1.5">
          <h3 className="flex items-center gap-2 font-display text-lg font-semibold leading-snug tracking-tight">
            <Icon aria-hidden className="h-5 w-5 shrink-0 text-gold" />
            {title}
          </h3>
          <p className="text-caption text-muted-foreground">{scopeOf(parlay, kind)}</p>
          <p className="flex flex-wrap items-center gap-2">
            <ParlayOutcomeBadge status={parlay.status} progress={parlay.progress} />
            {over ? <Units value={parlay.profit_units} className="text-sm" /> : null}
            {evaluation ? <EvaluationBadge /> : null}
          </p>
        </div>
        <p className="shrink-0 text-right" data-testid="parlay-summary">
          <span
            className="numeric block font-display text-[2rem] font-extrabold leading-none tracking-tight text-gold-strong"
            data-testid="parlay-combined-odds"
          >
            {formatOdds(parlay.combined_odds)}
          </span>
          <span className="mt-1 block text-caption text-muted-foreground">
            {t("parlays.totalOdds")}
          </span>
        </p>
      </header>
      {begun ? (
        <div className="space-y-1.5 px-4 pb-3 sm:px-5" data-testid="parlay-progress">
          <LegBars parlay={parlay} />
          <p className="text-caption text-muted-foreground">{goneText(parlay, kind)}</p>
        </div>
      ) : null}
      <div className="border-t border-gold/20" data-testid="parlay-legs">
        {kind === "multiday" ? (
          groupByDay(parlay.legs).map((group) => (
            <section key={group.day} data-testid="parlay-day">
              <h4 className="bg-black/20 px-4 py-1.5 text-label text-muted-foreground sm:px-5">
                {formatDate(group.at)}
              </h4>
              <Legs legs={group.legs} />
            </section>
          ))
        ) : (
          <Legs legs={parlay.legs} />
        )}
      </div>
      <div className="space-y-1.5 border-t border-gold/20 px-4 py-3 sm:px-5">
        {/* once it ended, how likely it was says nothing */}
        {over ? null : (
          <>
            {p !== null ? (
              <p
                className="flex items-baseline justify-between gap-3 text-sm"
                title={t("records.parlay.pAllLowHelp")}
                data-testid="parlay-all"
              >
                <span className="text-muted-foreground">{t("records.parlay.pAllLow")}</span>
                <b className="numeric text-lg font-semibold leading-none">
                  {fmtPct(p, p < 0.01 ? 2 : 0)}
                </b>
              </p>
            ) : null}
            {chance}
          </>
        )}
        {notes}
        {at ? (
          <p className="text-caption text-subtle-foreground">
            {t(`records.parlay.${parlay.settled_at ? "settledAt" : "builtAt"}`, {
              when: formatRelative(at),
            })}
          </p>
        ) : null}
        <CorrectionNote corrections={parlay.corrections} record="parlay" />
      </div>
      {footer}
    </article>
  );
}
