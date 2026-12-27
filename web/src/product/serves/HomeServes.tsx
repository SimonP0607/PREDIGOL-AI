/**
 * Inicio's line of «Qué le sirve» (UX-532): the first of the reader's clubs that plays today for the table and where it ends with a win, and the
 * way to the rest. Nothing on a day without one, for a club whose place nothing can move, or if it could not be read: it is an extra.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { TeamNeeds } from "@/lib/api/v1/types_team_needs";
import { formatTime, relativeDay } from "@/lib/time";
import { Card } from "@/product/shared/States";
import { placeOf, rangeOf, samePlace } from "./model";
import { t } from "./text";

/** The one Inicio tells: today's first, or one that is playing. */
export function ofToday(teams: readonly TeamNeeds[]): TeamNeeds | undefined {
  return teams.find(
    (x) =>
      samePlace(x) === null &&
      (x.match.status_group === "live" || relativeDay(new Date(x.match.kickoff_at)) === "today"),
  );
}

export function HomeServesView({ teams }: { teams: readonly TeamNeeds[] }) {
  const mine = ofToday(teams);
  if (!mine) return null;
  const { team, match, win } = mine;
  const place = placeOf(mine.rank);
  return (
    <Card as="div" className="overflow-hidden" data-testid="home-serves">
      <Link
        to="/que-le-sirve"
        className="flex items-center gap-3 px-4 py-3.5 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <TeamLogo src={team.logo_url} name={team.name} size={32} />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">
            {t("serves.home.text", { team: team.name, range: rangeOf(win) })}
          </span>
          <span className="block text-caption text-muted-foreground">
            {match.status_group === "live"
              ? t("serves.home.live", { place })
              : t("serves.home.when", { place, time: formatTime(match.kickoff_at) })}
          </span>
          <span className="mt-0.5 inline-flex items-center gap-0.5 text-sm font-semibold text-primary">
            {t("serves.home.all")}
            <ChevronRight aria-hidden className="h-4 w-4" />
          </span>
        </span>
      </Link>
    </Card>
  );
}

export function HomeServes() {
  const query = useQuery(live.myNeeds);
  return query.data ? <HomeServesView teams={query.data.data} /> : null;
}
