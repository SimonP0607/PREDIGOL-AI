/**
 * «Dónde verlo» (UX-534): the matches of a day whose channel in Colombia is known, by the hour, and on what - the ones being played too, not
 * the ones that ended. By channel, or only the reader's teams. Who shows each league is `rights.ts`, written by hand and read again when
 * its rights end. No price and no forecast: it is open in «Solo fútbol» too.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Tv } from "lucide-react";
import { TeamName } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary } from "@/lib/api/v1/types";
import { useAuth } from "@/lib/auth/AuthProvider";
import { ownTeams } from "@/product/favorites/follow";
import { competitionLabel } from "@/product/matches/country";
import { formatDay, formatTime, shiftDay, todayKey, zonedInstant } from "@/lib/time";
import { dayMatchesQuery } from "@/product/matches/query";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { Channels } from "./Channels";
import { CHANNELS, whereToWatch, type Channel, type Where } from "./rights";
import { t } from "./text";

/** How many days ahead can be chosen. */
const DAYS = 7;

export interface Shown {
  match: MatchSummary;
  where: Where;
}

/** The matches of a day that can still be watched and whose channel is known, the first to begin first. */
export function shownOf(rows: readonly MatchSummary[]): Shown[] {
  return rows
    .filter((m) => m.status_group === "scheduled" || m.status_group === "live")
    .flatMap((match) => {
      const where = whereToWatch(match.competition.provider_league_id, match.kickoff_at);
      return where ? [{ match, where }] : [];
    })
    .sort(
      (a, b) => a.match.kickoff_at.localeCompare(b.match.kickoff_at) || a.match.id - b.match.id,
    );
}

type Filter = "all" | "mine" | Channel;

function Row({ match: m, where }: Shown) {
  return (
    <li className="border-t border-border first:border-0">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.id) }}
        className="grid grid-cols-[4.25rem_minmax(0,1fr)] gap-x-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring sm:grid-cols-[5rem_minmax(0,1fr)_auto] sm:items-center"
      >
        <span className="numeric font-display text-sm font-bold">
          {m.status_group === "live" ? (
            <span className="text-primary">{t("tv.live")}</span>
          ) : (
            formatTime(m.kickoff_at)
          )}
        </span>
        <span className="min-w-0 space-y-1">
          <TeamName name={m.home.name} logo={m.home.logo_url} size={18} strong wrap />
          <TeamName name={m.away.name} logo={m.away.logo_url} size={18} strong wrap />
          <span className="block text-caption text-muted-foreground">
            {competitionLabel(m.competition)}
          </span>
        </span>
        <Channels
          where={where}
          className="col-start-2 mt-2 sm:col-start-3 sm:mt-0 sm:justify-end"
        />
      </Link>
    </li>
  );
}

export function TvPage() {
  const auth = useAuth();
  const today = todayKey();
  const [day, setDay] = useState(today);
  const [filter, setFilter] = useState<Filter>("all");
  const query = useQuery(dayMatchesQuery(day));
  const favorites = useQuery({ ...live.favorites, enabled: auth.status === "signed-in" });
  const mine = useMemo(() => new Set(ownTeams(favorites.data).map((x) => x.id)), [favorites.data]);
  const all = useMemo(() => shownOf(query.data?.rows ?? []), [query.data]);
  const channels = CHANNELS.filter((c) => all.some((x) => x.where.on.includes(c)));
  const shown = all.filter(({ match, where }) =>
    filter === "all"
      ? true
      : filter === "mine"
        ? mine.has(match.home.id) || mine.has(match.away.id)
        : where.on.includes(filter),
  );
  const days = Array.from({ length: DAYS }, (_, i) => shiftDay(today, i));
  const options: Filter[] = ["all", ...(mine.size > 0 ? (["mine"] as const) : []), ...channels];

  return (
    <div className="space-y-4">
      <PageTitle title={t("tv.title")} subtitle={t("tv.subtitle")} />
      <div className="space-y-1">
        <ChipChoice
          className="-mx-4 px-4 lg:mx-0 lg:px-0"
          label={t("tv.day")}
          value={day}
          onChange={(d) => {
            setDay(d);
            setFilter("all");
          }}
          testId="tv-day"
          options={days.map((d, i) => ({
            value: d,
            label:
              i < 2 ? t(`tv.${i === 0 ? "today" : "tomorrow"}`) : formatDay(zonedInstant(d, 12)),
          }))}
        />
        {options.length > 2 ? (
          <ChipChoice
            className="-mx-4 px-4 lg:mx-0 lg:px-0"
            label={t("tv.channel")}
            value={filter}
            onChange={setFilter}
            testId="tv-filter"
            options={options.map((f) => ({
              value: f,
              label: f === "all" || f === "mine" ? t(`tv.${f}`) : f,
            }))}
          />
        ) : null}
      </div>
      {query.isPending ? (
        <SkeletonCards count={4} />
      ) : query.isError ? (
        <Card>
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        </Card>
      ) : shown.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Tv aria-hidden className="h-5 w-5" />}
            title={t(all.length === 0 ? "tv.empty" : "tv.emptyFilter")}
            action={
              all.length > 0 ? (
                <button
                  type="button"
                  onClick={() => setFilter("all")}
                  className={buttonVariants({ variant: "secondary", size: "sm" })}
                >
                  {t("tv.seeAll")}
                </button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <Card as="div" className="overflow-hidden">
          <ul data-testid="tv-list">
            {shown.map((x) => (
              <Row key={x.match.id} {...x} />
            ))}
          </ul>
        </Card>
      )}
      <p className="text-caption text-muted-foreground">{t("tv.foot")}</p>
    </div>
  );
}
