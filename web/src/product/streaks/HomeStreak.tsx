/**
 * Inicio's line of «Rachas» (UX-522): one team that plays today and what it has been repeating - the reader's, if one of theirs has a run -
 * and how many more there are. Nothing on a day without them, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { StreakHighlight } from "@/lib/api/v1/types_streaks";
import { formatTime } from "@/lib/time";
import { HomeLine } from "@/product/home/HomeLine";
import { t } from "./text";

export function HomeStreakView({ data }: { data: StreakHighlight }) {
  if (!data.team) return null;
  const { team, main, next } = data.team;
  return (
    <HomeLine
      to="/streaks"
      testId="home-streak"
      lead={<TeamLogo src={team.logo_url} name={team.name} size={32} />}
      title={t("streaks.homeLine.text", {
        team: team.name,
        count: main.count,
        kind: t(`streaks.kind.${main.key}`),
      })}
      sub={[
        t("streaks.homeLine.when", { time: formatTime(next.kickoff_at) }),
        data.today > 1 ? t("streaks.homeLine.more", { count: data.today - 1 }) : null,
      ]
        .filter(Boolean)
        .join(" · ")}
    />
  );
}

export function HomeStreak() {
  const query = useQuery(live.streakHighlight);
  return query.data ? <HomeStreakView data={query.data.data} /> : null;
}
