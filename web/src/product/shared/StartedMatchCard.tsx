/**
 * A match that kicked off and the picks taken on it before (plan PICKS, F6; UX-510) - today's others, and those of a day gone by: the
 * match is said once - its teams, its score and where it stands - and every pick is one line, with the odds it was chosen at and how it
 * ended. A line opens to what the pick was: PrediGol's probability against the bookmakers', when it was chosen, what it paid just
 * before the match, and why. Frozen, never worked out again.
 */
import { Fragment, useState, type ComponentProps } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatOdds, toNumber } from "@/lib/i18n/format";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { MatchStateBadge, ResultBadge, Units } from "@/product/records/Badges";
import { CorrectionNote } from "@/product/records/CorrectionNote";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { WhyPickLink } from "@/product/picks/WhyPick";
import { startedScore, type LinePick, type StartedMatchGroup } from "@/product/picks/started";
import { EdgeWords } from "./EdgeWords";
import { OddsPill, ProbCompare } from "./Bits";
import { pickAlone, pickHeading } from "./markets";

/** What it paid just before the match against what it was taken at, in words; null without that last reading. */
export function closeText(p: Pick<LinePick, "odds_taken" | "near_close_odds">): string | null {
  const taken = toNumber(p.odds_taken);
  const close = toNumber(p.near_close_odds);
  if (taken === null || close === null) return null;
  if (formatOdds(taken) === formatOdds(close)) return t("picks.started.closeSame");
  return t(close < taken ? "picks.started.closeBetter" : "picks.started.closeWorse", {
    odds: formatOdds(close),
  });
}

/** Before the whistle, or with a state nobody knows, the match says it: never an empty place (plan PICKS, U4). */
function quietText(p: LinePick): string | null {
  const phase = matchPhaseOf(p.status_short, p.kickoff_at, Date.now(), p.phase);
  if (phase === "scheduled") return t("picks.waitingKickoff");
  return phase === "unknown" ? t("common.status.unknown") : null;
}

/** None for a reader who chose to see no price or pick (PM-14-07), as every pick card. */
export function StartedMatchCard(props: ComponentProps<typeof StartedMatchCardBody>) {
  if (useNoPrices()) return null;
  return <StartedMatchCardBody {...props} />;
}

function StartedMatchCardBody({ group }: { group: StartedMatchGroup }) {
  const { head, picks } = group;
  const quiet = quietText(head);
  return (
    <section
      data-testid="started-match"
      data-fixture={group.fixtureId}
      aria-label={`${head.home.name} - ${head.away.name}`}
      className="card-surface overflow-hidden rounded-feature"
    >
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(group.fixtureId) }}
        className="block px-4 pb-3 pt-3.5 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <CompetitionTag
            name={head.competition.name}
            logo={head.competition.logo_url}
            flag={head.competition.flag_url}
            country={head.competition.country}
            className="min-w-[9rem] flex-1"
          />
          {quiet ? (
            <span
              className="text-caption text-muted-foreground"
              data-testid="started-pick-quiet"
              data-phase={matchPhaseOf(head.status_short, head.kickoff_at, Date.now(), head.phase)}
            >
              {quiet}
            </span>
          ) : head.phase === "finished" ? (
            <span className="text-caption text-muted-foreground">
              {t("common.status.finished")}
            </span>
          ) : (
            // the score is beside each team
            <MatchStateBadge match={{ ...head, live_home: null, live_away: null }} />
          )}
        </span>
        <Matchup
          home={{ name: head.home.name, logo: head.home.logo_url }}
          away={{ name: head.away.name, logo: head.away.logo_url }}
          score={startedScore(head)}
          live={isLivePhase(head.phase)}
          className="pt-2.5"
        />
      </Link>
      <ul>
        {picks.map((p) => (
          <StartedLine key={p.pick_id} pick={p} />
        ))}
      </ul>
    </section>
  );
}

function StartedLine({ pick }: { pick: LinePick }) {
  const [open, setOpen] = useState(false);
  const id = `started-${pick.pick_id}`;
  const chosen = {
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  };
  const label = pickAlone(chosen);
  const { result } = pick;
  const close = closeText(pick);
  return (
    <li
      className="border-t border-border/70"
      data-testid="started-pick"
      data-phase={pick.phase}
      data-result={result ?? "open"}
    >
      {/* under 340 px the odds and the result go under the pick: its words stay whole */}
      <div className="flex items-center gap-2 px-4 py-2.5 max-[339px]:flex-wrap">
        <button
          type="button"
          onClick={() => setOpen((now) => !now)}
          aria-expanded={open}
          aria-controls={id}
          aria-label={t(open ? "picks.started.less" : "picks.started.more", { selection: label })}
          data-testid="started-toggle"
          className="tap-y group relative flex min-w-0 flex-1 items-center gap-1.5 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring max-[339px]:basis-full"
        >
          <span className="min-w-0 break-words text-sm font-semibold group-hover:text-primary">
            {label}
          </span>
          <ChevronDown
            aria-hidden
            className={cn(
              "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
              open && "rotate-180",
            )}
          />
        </button>
        <OddsPill odds={pick.odds_taken} best={false} size="sm" />
        {result ? <ResultBadge status={result} /> : null}
      </div>
      {open ? (
        <div id={id} className="space-y-3 px-4 pb-4 pt-1" data-testid="started-detail">
          <p className="text-overline text-muted-foreground">{pickHeading(chosen).market}</p>
          <ProbCompare model={pick.p_model} market={pick.p_market} />
          <EdgeWords pickId={pick.pick_id} model={pick.p_model} market={pick.p_market} />
          <p className="text-sm text-foreground-soft">
            {[
              t("picks.started.taken", {
                time: formatTime(pick.taken_at),
                odds: formatOdds(pick.odds_taken),
              }),
              close,
            ]
              .filter(Boolean)
              .map((line, i) => (
                <Fragment key={i}>{i > 0 ? ` ${line}` : line}</Fragment>
              ))}{" "}
            {result ? <Units value={pick.profit_units} className="whitespace-nowrap" /> : null}
          </p>
          <WhyPickLink pickId={pick.pick_id} fixtureId={pick.fixture_id} why={pick.why} />
        </div>
      ) : null}
      <CorrectionNote corrections={pick.corrections} record="result" className="px-4 pb-3" />
    </li>
  );
}
