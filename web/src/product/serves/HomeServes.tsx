/**
 * Inicio's line of «Qué le sirve» (UX-532): the first of the reader's clubs that plays today for the table and where it ends with a win, and the
 * way to the rest. Nothing on a day without one, for a club whose place nothing can move, or if it could not be read: it is an extra.
 */
import { useQuery } from "@tanstack/react-query";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { TeamNeeds } from "@/lib/api/v1/types_team_needs";
import { formatTime, relativeDay } from "@/lib/time";
import { HomeLine } from "@/product/home/HomeLine";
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
    <HomeLine
      to="/que-le-sirve"
      testId="home-serves"
      lead={<TeamLogo src={team.logo_url} name={team.name} size={32} />}
      title={t("serves.home.text", { team: team.name, range: rangeOf(win) })}
      sub={
        match.status_group === "live"
          ? t("serves.home.live", { place })
          : t("serves.home.when", { place, time: formatTime(match.kickoff_at) })
      }
    />
  );
}

export function HomeServes() {
  const query = useQuery(live.myNeeds);
  return query.data ? <HomeServesView teams={query.data.data} /> : null;
}
