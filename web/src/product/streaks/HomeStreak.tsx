/**
 * Inicio's line of «Rachas» (UX-522): one team that plays today and what it has been repeating - the reader's, if one of theirs has a run -
 * and the way to the rest. Nothing on a day without them, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { StreakHighlight } from "@/lib/api/v1/types_streaks";
import { formatTime } from "@/lib/time";
import { Card } from "@/product/shared/States";
import { t } from "./text";

export function HomeStreakView({ data }: { data: StreakHighlight }) {
  if (!data.team) return null;
  const { team, main, next } = data.team;
  return (
    <Card as="div" className="overflow-hidden" data-testid="home-streak">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(next.fixture_id) }}
        className="flex items-center gap-3 px-4 pb-2 pt-3.5 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <TeamLogo src={team.logo_url} name={team.name} size={32} />
        <span className="min-w-0">
          <span className="block text-sm font-semibold leading-snug">
            {t("streaks.homeLine.text", {
              team: team.name,
              count: main.count,
              kind: t(`streaks.kind.${main.key}`),
            })}
          </span>
          <span className="block text-caption text-muted-foreground">
            {t("streaks.homeLine.when", { time: formatTime(next.kickoff_at) })}
          </span>
        </span>
      </Link>
      <Link
        to="/streaks"
        data-testid="home-streaks-all"
        className="tap-y relative mx-4 mb-3 inline-flex items-center gap-0.5 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {t("streaks.homeLine.all", { count: data.today })}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </Card>
  );
}

export function HomeStreak() {
  const query = useQuery(live.streakHighlight);
  return query.data ? <HomeStreakView data={query.data.data} /> : null;
}
