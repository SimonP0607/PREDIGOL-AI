/**
 * «Qué le sirve a tu equipo» (UX-532): the clubs the reader follows that play for the table in the next days, and what each result does to
 * the place of each. A club they do not follow has the same on its own page. Points and places - no price, no forecast -, so it is open in
 * «Solo fútbol» too.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ListOrdered, Star } from "lucide-react";
import { CompetitionName, TeamLogo } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import type { TeamNeeds } from "@/lib/api/v1/types_team_needs";
import { useAuth } from "@/lib/auth/AuthProvider";
import { ownTeams } from "@/product/favorites/follow";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { marksIn, MARK_ORDER } from "@/product/shared/zoneMarkModel";
import { MarksLegend } from "@/product/shared/zoneMarks";
import { placeOf, whenOf } from "./model";
import { Serves } from "./Serves";
import { t } from "./text";

const LINK =
  "underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

export function TeamCard({ data }: { data: TeamNeeds }) {
  const { team, match, competition } = data;
  const points = data.rows[data.rank - 1]?.points ?? 0;
  return (
    <Card as="article" className="space-y-3.5 p-4" data-testid="serves-team">
      <header className="flex items-center gap-3">
        <TeamLogo src={team.logo_url} name={team.name} size={38} />
        <div className="min-w-0">
          <h2 className="font-display text-lg font-bold leading-tight">
            <Link
              to="/teams/$teamId"
              params={{ teamId: String(team.id) }}
              className={`tap-y relative ${LINK}`}
            >
              {team.name}
            </Link>
          </h2>
          <p className="text-caption text-muted-foreground">
            {t("serves.now", {
              place: placeOf(data.rank),
              points: t("serves.points", { count: points }),
            })}
          </p>
        </div>
      </header>
      <p className="text-caption text-muted-foreground">
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(match.fixture_id) }}
          className={`tap-y relative font-semibold text-foreground ${LINK}`}
        >
          {match.home.name} – {match.away.name}
        </Link>
        <span className="block">
          <CompetitionName competition={competition} /> · {whenOf(match)}
        </span>
      </p>
      <Serves data={data} />
    </Card>
  );
}

function Nothing({ follows }: { follows: boolean }) {
  return follows ? (
    <EmptyState
      icon={<ListOrdered aria-hidden className="h-5 w-5" />}
      title={t("serves.empty.none")}
      body={t("serves.empty.noneBody")}
    />
  ) : (
    <EmptyState
      icon={<Star aria-hidden className="h-5 w-5" />}
      title={t("serves.empty.noTeams")}
      body={t("serves.empty.noTeamsBody")}
      action={
        <Link
          to="/profile/$section"
          params={{ section: "football" }}
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t("serves.empty.choose")}
        </Link>
      }
    />
  );
}

export function ServesPage() {
  const auth = useAuth();
  const query = useQuery(live.myNeeds);
  const favorites = useQuery({ ...live.favorites, enabled: auth.status === "signed-in" });
  const teams = query.data?.data;
  return (
    <div className="space-y-4">
      <PageTitle title={t("serves.title")} subtitle={t("serves.subtitle")} />
      {query.isPending || (teams?.length === 0 && favorites.isLoading) ? (
        <SkeletonCards count={2} />
      ) : !teams ? (
        <Card>
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        </Card>
      ) : teams.length === 0 ? (
        <Card>
          <Nothing follows={ownTeams(favorites.data).length > 0} />
        </Card>
      ) : (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          {teams.map((x) => (
            <TeamCard key={x.team.id} data={x} />
          ))}
        </div>
      )}
      {teams?.length ? (
        <MarksLegend
          marks={MARK_ORDER.filter((m) =>
            teams.some((x) => marksIn(x.rows, x.zones_reviewed).includes(m)),
          )}
          reviewed={teams.every((x) => x.zones_reviewed)}
          testId="serves-legend"
        />
      ) : null}
      <p className="text-caption text-muted-foreground">
        {teams?.length ? `${t("serves.foot")} ` : null}
        {t("serves.other")}{" "}
        <Link to="/teams" className={`tap-y relative font-semibold text-primary ${LINK}`}>
          {t("serves.search")}
        </Link>
      </p>
    </div>
  );
}
