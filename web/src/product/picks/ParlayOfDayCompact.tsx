/**
 * The parlay of the day as the side column of Picks draws it (lámina K08), and Inicio at every width (láminas I01/I06/I07):
 * one line per selection with its price, the combined
 * price in gold, the chance of hitting them all when PrediGol has it, and the way to the whole parlay. Its reasons live in
 * Parlays; this column only points there. Once it has begun it says how it goes, and each selection how it ended (UX-585).
 */
import { Link } from "@tanstack/react-router";
import { t } from "@/lib/i18n";
import { formatOdds, localPct, toNumber } from "@/lib/i18n/format";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { cn } from "@/lib/utils";
import { ParlayOutcomeBadge, Units } from "@/product/records/Badges";
import { ResultMark } from "@/product/records/mine/ResultMark";
import { parlayOutcome } from "@/product/records/model";
import { selectionLabel } from "@/product/shared/markets";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";

/** The states a parlay ends in: from then on, how likely it was says nothing. */
const ENDED = new Set<ParlayRecord["status"]>(["WON", "LOST", "VOID", "PARTIAL_VOID"]);

export function ParlayOfDayCompact({
  parlay,
  evaluation,
  to = "/parlays",
}: {
  parlay: ParlayRecord;
  evaluation: boolean;
  /** Where it is whole: Parlays has today's, the earlier ones are in their own page; null when no page holds it any more. */
  to?: "/parlays" | "/parlays/history" | null;
}) {
  const over = ENDED.has(parlay.status);
  const p = over ? null : toNumber(parlay.p_all_low);
  const begun = !["scheduled", "building"].includes(parlayOutcome(parlay.status, parlay.progress));
  return (
    <article
      className={cn(
        "space-y-3 rounded-[1.25rem] p-5",
        evaluation ? "card-surface" : "surface-gold hairline-gold",
      )}
      data-testid="picks-side-parlay"
    >
      <div className="flex items-center justify-between gap-2">
        {evaluation ? (
          <UserStatusBadge
            state={{
              user_status: "EVALUATION",
              status_reason: "evaluation",
              context_pending: false,
            }}
            pendingNote={false}
          />
        ) : begun ? (
          <span className="flex items-center gap-2">
            <ParlayOutcomeBadge status={parlay.status} progress={parlay.progress} />
            {over ? <Units value={parlay.profit_units} className="text-xs" /> : null}
          </span>
        ) : (
          <span />
        )}
        <span className="text-caption text-muted-foreground">
          {t("parlays.legs", { count: parlay.legs.length })}
        </span>
      </div>
      <ol className="space-y-2.5">
        {parlay.legs.map((leg, i) => (
          <li
            key={leg.leg_no}
            className="flex items-start gap-2.5 text-sm"
            data-testid="compact-leg"
          >
            {leg.status === "PENDING" ? (
              <span className="numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold text-gold-foreground">
                {i + 1}
              </span>
            ) : (
              <ResultMark status={leg.status} testId="compact-leg-mark" />
            )}
            {/* the selection and, under it, its match whole: on one line «Ceramica Cleopat…» lost the rival (UX-477); it opens that
                match, as every selection of a parlay does (UX-490) */}
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(leg.match.fixture_id) }}
              data-testid="compact-leg-match"
              className="tap-y group/match relative min-w-0 flex-1 rounded-md leading-6 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              {selectionLabel({
                market_key: leg.market_key,
                selection: leg.selection,
                line: leg.line,
                home: leg.match.home.name,
                away: leg.match.away.name,
              })}
              <span className="block text-caption leading-snug text-muted-foreground transition-colors group-hover/match:text-foreground">
                {leg.match.home.name} – {leg.match.away.name}
              </span>
            </Link>
            <span className="numeric shrink-0 font-semibold leading-6">{formatOdds(leg.odds)}</span>
          </li>
        ))}
      </ol>
      <div className="flex items-end justify-between gap-3 border-t border-border/70 pt-3">
        <div>
          <div className="text-overline text-muted-foreground">{t("parlays.totalOdds")}</div>
          <div className="numeric font-display text-3xl font-extrabold text-gold">
            {formatOdds(parlay.combined_odds)}
          </div>
        </div>
        {p !== null ? (
          <div className="text-right">
            <div className="text-caption text-muted-foreground">{t("records.parlay.pAllLow")}</div>
            <div className="numeric font-semibold">{localPct(p, 0)}</div>
          </div>
        ) : null}
      </div>
      {to ? (
        <Link
          to={to}
          className="flex h-11 items-center justify-center rounded-xl border border-gold/55 bg-gold/10 text-sm font-semibold text-gold hover:bg-gold/15 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          data-testid="picks-side-parlay-open"
        >
          {t("home.parlays.seeDetail")}
        </Link>
      ) : null}
    </article>
  );
}
