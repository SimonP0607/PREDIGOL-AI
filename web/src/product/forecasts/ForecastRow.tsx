/**
 * A match of the forecasts of Picks (UX-617): when it is, who plays and, at its right, the likeliest of its three outcomes, the three as a bar and how
 * many of a hundred forecasts like it have come true. While it is played, that it was said before; once it is over, its goals and whether that
 * outcome was the one. The whole row is one link, to the match; a screen reader gets the three shares in words.
 */
import { Link } from "@tanstack/react-router";
import { Check, X } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { pct } from "@/lib/format";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { TimeCell } from "@/product/matches/MatchRow";
import { rowScore, type MatchItem } from "@/product/matches/model";
import type { RowForecast } from "@/product/matches/rowForecast";
import { forecastWords, PickTag } from "@/product/matches/RowMarks";
import type { DayForecast } from "./model";

const SIDES = ["home", "draw", "away"] as const;

/** The three outcomes as one bar, home first: the likeliest in the action's green. For the eye: its row says it in words. */
export function ThreeBar({ of, className }: { of: RowForecast; className?: string | undefined }) {
  return (
    <span aria-hidden data-testid="three-bar" className={cn("flex h-1.5 gap-0.5", className)}>
      {SIDES.map((side) => (
        <span
          key={side}
          data-top={side === of.top || undefined}
          // never so thin that it cannot be seen: an outcome of 2 % is there
          className={cn(
            "min-w-[3px] rounded-full",
            side === of.top ? "bg-primary" : "bg-foreground/25",
          )}
          style={{ flexGrow: Math.max(of[side], 0.001), flexBasis: 0 }}
        />
      ))}
    </span>
  );
}

function Side({
  item,
  side,
  top,
  goals,
}: {
  item: MatchItem;
  side: "home" | "away";
  top: boolean;
  goals: number | null;
}) {
  const team = item.match[side];
  return (
    <span
      className={cn(
        "flex min-w-0 items-center gap-2 leading-tight",
        top ? "font-semibold" : "text-foreground-soft",
      )}
    >
      <TeamLogo src={team.logo_url} name={team.name} size={20} />
      <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{team.name}</span>
      {goals === null ? null : (
        <span className="numeric shrink-0 font-display font-bold text-foreground">{goals}</span>
      )}
    </span>
  );
}

function Verdict({ hit }: { hit: boolean }) {
  const Icon = hit ? Check : X;
  return (
    <span
      data-testid="forecast-hit"
      data-hit={hit}
      className={cn(
        "flex h-5 w-5 shrink-0 items-center justify-center rounded-full",
        hit ? "bg-primary/15 text-primary" : "bg-foreground/10 text-muted-foreground",
      )}
    >
      <Icon aria-hidden className="h-3.5 w-3.5" />
    </span>
  );
}

export function ForecastRow({ forecast, league }: { forecast: DayForecast; league: string }) {
  const { item, top, topPercent, happens, hit } = forecast;
  const { match } = item;
  const score = rowScore(item);
  // under the bar: what came of it, that the match has begun since, or how often one like it comes true
  const under =
    hit !== null
      ? t(hit ? "picks.forecasts.hit" : "picks.forecasts.missed")
      : item.group === "live"
        ? t("picks.forecasts.before")
        : item.group !== "scheduled"
          ? t("common.status.awaiting")
          : happens === null
            ? null
            : t("picks.forecasts.happens", { n: happens });
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(match.id) }}
      data-testid="forecast-row"
      data-fixture-id={match.id}
      data-top={top}
      className={cn(
        "relative flex items-center gap-x-3 gap-y-2 px-4 py-3 transition-colors max-[359px]:flex-wrap hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5",
        item.group === "live" && "shadow-[inset_2px_0_0_var(--color-primary)]",
      )}
    >
      <span className="w-[3.25rem] shrink-0 min-[360px]:w-14">
        <TimeCell item={item} />
      </span>
      <span className="min-w-0 flex-1 space-y-1.5 text-sm">
        <Side item={item} side="home" top={top === "home"} goals={score?.home ?? null} />
        <Side item={item} side="away" top={top === "away"} goals={score?.away ?? null} />
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption leading-snug text-muted-foreground">
          {league}
          <PickTag item={item} />
        </span>
      </span>
      {/* on the narrowest phones it goes under the teams, whose names need the room */}
      <span
        aria-hidden
        className="w-[5.75rem] shrink-0 max-[359px]:ml-16 max-[359px]:w-full max-[359px]:shrink min-[390px]:w-[6.25rem] @min-[34rem]:w-44"
      >
        <span className="flex items-center justify-between gap-2">
          <span className="numeric font-display text-lg font-bold leading-none text-primary">
            {pct(topPercent / 100, 0)}
          </span>
          {hit === null ? (
            <span className="text-caption text-muted-foreground">
              {t(top === "draw" ? "picks.forecasts.draw" : "picks.forecasts.wins")}
            </span>
          ) : (
            <Verdict hit={hit} />
          )}
        </span>
        <ThreeBar of={forecast} className="mt-1.5" />
        {under ? (
          <span className="mt-1.5 block text-caption leading-tight text-muted-foreground">
            {under}
          </span>
        ) : null}
      </span>
      <span className="sr-only">
        {[forecastWords(forecast, match.home.name, match.away.name), under]
          .filter(Boolean)
          .join(". ")}
      </span>
    </Link>
  );
}
