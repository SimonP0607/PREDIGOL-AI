/**
 * What Inicio opens with on a day without picks (UX-618): a match, and not what is missing. Who plays and what for, PrediGol's forecast with its
 * three outcomes and how often one like it comes true, and the way to it and to the rest. That there are no picks is the last line, with
 * why behind it, as the page of the forecasts says it. In «solo fútbol» or a pause (PM-14-07) nothing of picks is said: a forecast is
 * neither a price nor a pick.
 */
import { Link } from "@tanstack/react-router";
import { ArrowRight, ChevronDown, CircleCheck } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { TeamLogo } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import type { NoPick } from "@/lib/api/v1/types_today";
import { pct } from "@/lib/format";
import { t } from "@/lib/i18n";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ThreeBar } from "@/product/forecasts/ForecastRow";
import { WhyChip } from "@/product/favorites/WhyChip";
import { happensOf, winnerBins } from "@/product/forecasts/model";
import { forecastWords } from "@/product/matches/RowMarks";
import { competitionLabel } from "@/product/matches/country";
import { noPickView } from "@/product/records/noPick";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import type { DayMatch } from "./dayMatch";

const WAY =
  "tap-y relative inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** The day's picks in the last line: that there are none, with why behind it, or that the day is still being looked at. */
function NoPicks({ noPick }: { noPick: NoPick | null }) {
  const view = noPickView(noPick);
  if (view.kind === "reviewing") {
    return (
      <p className="py-3 text-sm text-muted-foreground" data-testid="home-hero-picks">
        {t("picks.forecasts.reviewing")} {t("picks.forecasts.reviewingBody")}
      </p>
    );
  }
  const why =
    view.kind === "none"
      ? view.why
      : view.kind === "no_matches"
        ? t("records.noPick.noMatchesBody")
        : t("records.noPick.reasonError");
  return (
    <details className="group text-sm text-muted-foreground" data-testid="home-hero-picks">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        {t("picks.forecasts.noPicks")}
        <span className="inline-flex items-center gap-1 font-semibold text-foreground">
          {t("picks.forecasts.why")}
          <ChevronDown
            aria-hidden
            className="h-4 w-4 transition-transform group-open:rotate-180 motion-reduce:transition-none"
          />
        </span>
      </summary>
      <p className="max-w-prose pb-3 leading-relaxed">
        {why} {t("records.daily.emptyBody")}
      </p>
    </details>
  );
}

export function DayMatchHero({
  of,
  noPick,
  picks = true,
}: {
  of: DayMatch;
  noPick: NoPick | null;
  /** False in «solo fútbol» or a pause: nothing is said of picks, nor is there a way to their page. */
  picks?: boolean;
}) {
  const { match, forecast, stakes, why } = of;
  const open = useTransparencyOpen();
  const record = useQuery({ ...live.transparency(undefined), enabled: open });
  const often = happensOf(winnerBins(record.data?.data), forecast[forecast.top]);
  const sides = [
    { side: "home", name: match.home.name, place: "text-left" },
    { side: "draw", name: t("common.draw"), place: "text-center" },
    { side: "away", name: match.away.name, place: "text-right" },
  ] as const;
  return (
    <section
      data-testid="home-hero"
      data-state="match"
      data-fixture-id={match.fixture_id}
      aria-label={t(`home.hero.match.${of.when}`)}
      className="surface-pitch relative overflow-hidden rounded-feature px-5 pt-5 sm:px-6"
    >
      <p className="flex items-baseline justify-between gap-3">
        <span className="text-overline text-primary">{t(`home.hero.match.${of.when}`)}</span>
        <time dateTime={match.kickoff_at} className="numeric text-sm font-semibold">
          {formatTime(match.kickoff_at)}
        </time>
      </p>
      <div className="mt-3 grid gap-x-10 gap-y-5 @2xl:grid-cols-2">
        <div className="min-w-0" data-guide="home-day">
          <h2 className="space-y-2.5 font-display text-xl font-bold leading-tight tracking-tight sm:text-2xl">
            {[match.home, match.away].map((team) => (
              <span key={team.id} className="flex min-w-0 items-center gap-3">
                <TeamLogo src={team.logo_url} name={team.name} size={36} />
                <span className="min-w-0 [overflow-wrap:anywhere]">{team.name}</span>
              </span>
            ))}
          </h2>
          {stakes ? (
            <p className="mt-2.5 text-sm text-foreground-soft" data-testid="home-hero-body">
              {stakes}
            </p>
          ) : null}
          <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
            {competitionLabel(match.competition)}
            {why ? <WhyChip why={why} /> : null}
          </p>
        </div>
        <div className="min-w-0">
          <p className="mb-2.5 text-caption font-semibold text-foreground-soft">
            {t("home.hero.match.forecast")}
          </p>
          <ThreeBar of={forecast} className="h-3 gap-1" />
          <span className="sr-only">
            {forecastWords(forecast, match.home.name, match.away.name)}
          </span>
          <span aria-hidden className="mt-2 grid grid-cols-3 gap-3">
            {sides.map(({ side, name, place }) => (
              <span key={side} className={cn("min-w-0", place)}>
                <span
                  className={cn(
                    "numeric block font-display text-2xl font-bold leading-none",
                    side === forecast.top ? "text-primary" : "text-foreground",
                  )}
                >
                  {pct(forecast[side], 0)}
                </span>
                <span className="mt-1 block hyphens-auto text-caption leading-tight text-muted-foreground [overflow-wrap:anywhere]">
                  {name}
                </span>
              </span>
            ))}
          </span>
          {/* the record comes a moment later: its line is there from the start */}
          {open && (record.isPending || often !== null) ? (
            <p
              className={cn(
                "mt-3.5 flex items-start gap-2 text-sm text-foreground-soft",
                often === null && "invisible",
              )}
              aria-hidden={often === null || undefined}
              data-testid="home-hero-often"
            >
              <CircleCheck aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              {t("home.hero.match.often", { n: often ?? 50 })}
            </p>
          ) : null}
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1">
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(match.fixture_id) }}
          data-testid="home-hero-link"
          className={buttonVariants({ variant: "primary" })}
        >
          {t("home.hero.match.see")}
          <ArrowRight aria-hidden className="h-4 w-4" />
        </Link>
        {picks ? (
          <Link to="/picks" data-testid="home-hero-all" className={WAY}>
            {t("home.hero.match.all")}
            <ArrowRight aria-hidden className="h-4 w-4" />
          </Link>
        ) : null}
      </div>
      <div className={cn("mt-4", picks && "border-t border-foreground/10")}>
        {picks ? <NoPicks noPick={noPick} /> : null}
      </div>
    </section>
  );
}
