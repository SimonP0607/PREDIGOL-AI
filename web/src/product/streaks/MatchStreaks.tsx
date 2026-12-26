/**
 * «Rachas» in the page of a match (UX-522), before it starts: what each of the two arrives repeating, three things at most, and the way to
 * all of them. With nothing on either side the card is not there, and one that could not be read is not told as «none».
 */
import { useQuery } from "@tanstack/react-query";
import { Flame } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { TeamName } from "@/components/football/Logos";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import type { MatchStreaks } from "@/lib/api/v1/types_streaks";
import { Block } from "@/product/match/ui";
import { SkeletonBlock } from "@/product/shared/States";
import { t } from "./text";

/** What is told of a side: the rest is in its row of «Rachas». */
const TOLD = 3;

export function MatchStreaksView({ data }: { data: MatchStreaks }) {
  if (data.home.lines.length === 0 && data.away.lines.length === 0) return null;
  return (
    <div data-testid="match-streaks">
      <Block title={t("streaks.match.title")} icon={<Flame />}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-3 max-[339px]:grid-cols-1">
          {[data.home, data.away].map((side) => (
            <div key={side.team.id} className="min-w-0 space-y-1.5">
              <TeamName
                name={side.team.name}
                logo={side.team.logo_url}
                size={20}
                wrap
                className="text-sm font-semibold"
              />
              {side.lines.length === 0 ? (
                <p className="text-sm text-muted-foreground">{t("streaks.match.none")}</p>
              ) : (
                <ul className="space-y-1.5">
                  {side.lines.slice(0, TOLD).map((line) => (
                    <li key={line.key} className="text-sm leading-snug" data-key={line.key}>
                      <b className="numeric font-display text-base text-primary">{line.count}</b>{" "}
                      {t(`streaks.kind.${line.key}`)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
        <Link
          to="/streaks"
          className="tap-y relative mt-3 inline-flex text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("streaks.match.all")}
        </Link>
      </Block>
    </div>
  );
}

export function MatchStreaksBlock({ fixtureId }: { fixtureId: string }) {
  const query = useQuery(live.matchStreaks(fixtureId));
  if (query.isPending) {
    return (
      <Block title={t("streaks.match.title")} icon={<Flame />}>
        <Loading className="space-y-2">
          <SkeletonBlock className="h-4 w-1/2" />
          <SkeletonBlock className="h-4 w-4/5" />
        </Loading>
      </Block>
    );
  }
  return query.data ? <MatchStreaksView data={query.data.data} /> : null;
}
