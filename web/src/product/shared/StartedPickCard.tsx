/**
 * A pre-match pick whose match has kicked off, as PrediGol took it: "PICK PREPARTIDO", the
 * time the price was taken, the price (no bookmaker: a reference), the model and the market at that
 * moment - frozen, never re-priced - and beside it, never mixed in, what the match is doing
 * now (minute and score), its result and its value against the last pre-match price (a
 * near-close price, not validated as the closing line - so the label says so).
 */
import type { ComponentProps, ReactNode } from "react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { hintProps } from "@/components/system/tapHint";
import { Link } from "@tanstack/react-router";
import { History } from "lucide-react";
import { cn } from "@/lib/utils";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatOdds, fmtSignedPct, fmtSignedPp } from "@/lib/i18n/format";
import { formatTime } from "@/lib/time";
import type { StartedPick } from "@/lib/api/v1/types_product";
import type { ResultStatus } from "@/lib/api/v1/types_records";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { MatchStateBadge, ResultBadge, Units } from "@/product/records/Badges";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { ASK_BUTTON, EvBadge, Kickoff, OddsPill, ProbCompare, ShadowBadge, TAG } from "./Bits";
import { WhyPickLink } from "@/product/picks/WhyPick";
import { PickDetailLink } from "@/product/picks/PickDetailLink";
import { startedScore } from "@/product/picks/started";
import { marketName, selectionLabel } from "./markets";

const RESULTS: Record<string, ResultStatus> = {
  win: "WIN",
  loss: "LOSS",
  push: "PUSH",
  void: "VOID",
  half_win: "HALF_WIN",
  half_loss: "HALF_LOSS",
};

/** As the pick card: none for a reader who chose to see no price or pick (PM-14-07). */
export function StartedPickCard(props: ComponentProps<typeof StartedPickCardBody>) {
  if (useNoPrices()) return null;
  return <StartedPickCardBody {...props} />;
}

function StartedPickCardBody({
  pick,
  shadow = false,
  className,
  footer,
  autoOpenWhy = false,
  hideMatch = false,
}: {
  pick: StartedPick;
  /** From the admin's shadow preview: labelled, never a recommendation. */
  shadow?: boolean;
  className?: string | undefined;
  /** Below the state: once the match is over, why it ended as it did (plan UX, B4: the Postpartido). */
  footer?: ReactNode;
  /** The explanation opens by itself: the reader came from «Más sobre este pick» (plan de Inicio, 2.3). */
  autoOpenWhy?: boolean;
  /** Inside a match's group the teams, competition and kick-off are said once, by the group (plan PICKS, F6). */
  hideMatch?: boolean;
}) {
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const result = pick.result_status ? RESULTS[pick.result_status] : undefined;
  const live = isLivePhase(pick.phase);
  // The badge has nothing to show before the whistle or when the provider's code is not one we know: say which, never
  // an empty «Estado actual» (plan PICKS, U4) - and never «Esperando el inicio» for a state nobody knows.
  const phaseNow = matchPhaseOf(pick.status_short, pick.kickoff_at, Date.now(), pick.phase);
  const quiet =
    phaseNow === "scheduled"
      ? t("picks.waitingKickoff")
      : phaseNow === "unknown"
        ? t("common.status.unknown")
        : null;
  const score = startedScore(pick);
  return (
    <article
      data-testid="started-pick"
      data-phase={pick.phase}
      data-result={pick.result_status ?? "open"}
      className={cn("card-surface flex flex-col rounded-feature", className)}
    >
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(pick.fixture_id) }}
        className="block rounded-t-feature focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {hideMatch ? null : (
          <>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1 px-4 pt-3.5">
              <CompetitionTag
                name={pick.competition.name}
                logo={pick.competition.logo_url}
                flag={pick.competition.flag_url}
                country={pick.competition.country}
                className="min-w-[9rem] flex-1"
              />
              <div className="ml-auto flex min-w-0 flex-wrap items-center justify-end gap-1.5">
                {shadow ? <ShadowBadge compact /> : null}
                <Kickoff at={pick.kickoff_at} />
              </div>
            </div>
            {/* Home above away, every name whole, the goals on the right (mobile UX audit). */}
            <Matchup
              home={{ name: pick.home.name, logo: pick.home.logo_url }}
              away={{ name: pick.away.name, logo: pick.away.logo_url }}
              score={score}
              live={live}
              className="px-4 pt-2.5"
            />
          </>
        )}

        <div className={cn("border-border/70 px-4 pb-2.5 pt-3", hideMatch ? "" : "mt-3 border-t")}>
          <div
            className="flex flex-wrap items-center gap-x-2 gap-y-1 text-micro font-semibold uppercase tracking-wider text-gold"
            {...hintProps(t("match.picks.prematchHelp"))}
          >
            <History aria-hidden className="h-3 w-3" />
            <span>{t("match.picks.prematchBadge")}</span>
            <span className="font-medium normal-case tracking-normal text-muted-foreground">
              · {t("match.picks.takenAt", { time: formatTime(pick.taken_at) })}
            </span>
          </div>
          <div className="mt-1.5 flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="text-overline text-muted-foreground">
                {marketName(pick.market_key)}
              </div>
              <div className="mt-1 break-words text-subheading" data-testid="pick-selection">
                {label}
              </div>
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1">
              <OddsPill odds={pick.odds_taken} best={false} size="md" />
              {/* Reference odds: no bookmaker for a reader (plan PICKS, D6); the owner finds it in the audit. */}
            </div>
          </div>
          <ProbCompare model={pick.p_model} market={pick.p_market} className="mt-3" />
        </div>
      </Link>
      {/* The figures with their help, beside the link (plan UX, A1, defect F16). */}
      <div
        className="flex flex-wrap items-center gap-x-2 gap-y-1.5 px-4 pb-3"
        data-testid="started-pick-figures"
      >
        <GlossaryTerm term="expectedValue" className="no-underline">
          <EvBadge ev={pick.ev} hint={false} />
        </GlossaryTerm>
        <GlossaryTerm term="edge" className={cn(TAG, "no-underline")}>
          {t("common.edge")} {fmtSignedPp(pick.edge)}
        </GlossaryTerm>
        {pick.evaluations > 1 ? (
          <span className="text-caption text-muted-foreground">
            {t("match.picks.evaluations", { count: pick.evaluations })}
          </span>
        ) : null}
      </div>

      <div className="flex flex-wrap gap-2 px-4 pb-3">
        <WhyPickLink
          pickId={pick.pick_id}
          fixtureId={pick.fixture_id}
          why={pick.why}
          autoOpen={autoOpenWhy}
          className={cn(ASK_BUTTON, "flex-none")}
        />
        <PickDetailLink pickId={pick.pick_id} className="flex-none" />
      </div>

      <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5 border-t border-border/70 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-caption text-subtle-foreground">{t("match.picks.stateNow")}</span>
          {result ? (
            <>
              <ResultBadge status={result} />
              <Units value={pick.profit_units} className="whitespace-nowrap text-xs" />
            </>
          ) : quiet ? (
            <span
              className="text-caption text-muted-foreground"
              data-testid="started-pick-quiet"
              data-phase={phaseNow}
            >
              {quiet}
            </span>
          ) : (
            <MatchStateBadge match={pick} />
          )}
        </div>
        {pick.near_close_odds !== null && pick.line_value !== null ? (
          <span
            className="numeric text-caption text-muted-foreground"
            data-testid="started-pick-line-value"
          >
            {t("match.picks.closeOdds", { odds: formatOdds(pick.near_close_odds) })} ·{" "}
            {t("match.picks.clv", { value: fmtSignedPct(pick.line_value) })}
          </span>
        ) : null}
      </div>
      {footer ? <div className="border-t border-border/70 px-4 py-2.5">{footer}</div> : null}
    </article>
  );
}
