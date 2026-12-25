/**
 * The parlay of the day as the side column of Picks draws it (lámina K08), and Inicio at every width (láminas I01/I06/I07):
 * one line per selection with its price, the combined
 * price in gold, the chance of hitting them all when PrediGol has it, and the way to the whole parlay. Its reasons live in
 * Parlays; this column only points there.
 */
import { Link } from "@tanstack/react-router";
import { t } from "@/lib/i18n";
import { formatOdds, localPct, toNumber } from "@/lib/i18n/format";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { cn } from "@/lib/utils";
import { selectionLabel } from "@/product/shared/markets";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";

export function ParlayOfDayCompact({
  parlay,
  evaluation,
}: {
  parlay: ParlayRecord;
  evaluation: boolean;
}) {
  const p = toNumber(parlay.p_all_low);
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
            <span className="numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold text-gold-foreground">
              {i + 1}
            </span>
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
          <div className="text-overline text-muted-foreground">{t("parlays.combinedOdds")}</div>
          <div className="numeric font-display text-3xl font-extrabold text-gold">
            {formatOdds(parlay.combined_odds)}
          </div>
        </div>
        {p !== null ? (
          <div className="text-right">
            <div className="text-caption text-muted-foreground">
              {t("parlays.builder.result.pAll")}
            </div>
            <div className="numeric font-semibold">{localPct(p, 0)}</div>
          </div>
        ) : null}
      </div>
      <Link
        to="/parlays"
        className="flex h-11 items-center justify-center rounded-xl border border-gold/55 bg-gold/10 text-sm font-semibold text-gold hover:bg-gold/15 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        data-testid="picks-side-parlay-open"
      >
        {t("home.parlays.seeDetail")}
      </Link>
    </article>
  );
}
