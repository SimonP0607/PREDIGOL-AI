/**
 * «Noticias» of a team (UX-511): what the press says of it before its matches, by match - who plays in one list and then the rest, as in the
 * match's own Noticias -, with the rumours folded. It comes from the news feed (GET /news?team=, FBI_NEWS_FEED), which also carries the
 * rival's: only the team's own are shown, each player once. Until UX-511 the tab said that the news «llegarán aquí», with the feed on.
 *
 * Over them, while FBI_NEWS_V2 is on, what is said of the team that is of no match (UX-552): who comes, who goes, its coach.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, Newspaper } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import type { TodayNewsItem } from "@/lib/api/v1/types_news";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t as translate } from "@/lib/i18n";
import { formatKickoff } from "@/lib/time";
import { competitionOf, each } from "@/product/news/front";
import { NewsCard } from "@/product/news/NewsCard";
import { Block, MatchLine } from "@/product/news/FrontParts";
import { StoryList } from "@/product/news/StoryParts";
import { t as ts } from "@/product/news/storyText";
import { useStoryList } from "@/product/news/useStories";
import { whoPlays } from "@/product/news/news";
import { WhoPlays } from "@/product/news/WhoPlays";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { t } from "./teamTableText";

/** The matches the team's news are of, each with its own, in the order the feed gives them. */
export function teamNewsByMatch(
  items: readonly TodayNewsItem[],
  teamId: number,
): Array<{ match: TodayNewsItem["match"]; items: TodayNewsItem[] }> {
  const by = new Map<number, { match: TodayNewsItem["match"]; items: TodayNewsItem[] }>();
  for (const e of each(items.filter((x) => x.item.team?.id === teamId))) {
    const group = by.get(e.match.fixture_id) ?? { match: e.match, items: [] };
    group.items.push(e);
    by.set(e.match.fixture_id, group);
  }
  return [...by.values()];
}

const FEW = new Set(["RUMOR", "OUTDATED"]);

function News({
  items,
  fixtureId,
  told,
  now,
}: {
  items: readonly TodayNewsItem[];
  fixtureId: string;
  told?: "RUMOR" | undefined;
  now?: number | undefined;
}) {
  const { groups, rest } = whoPlays(items.map((e) => e.item));
  return (
    <div className="space-y-2.5">
      <WhoPlays groups={groups} fixtureId={fixtureId} told={told} now={now} />
      {rest.map((item) => (
        <NewsCard key={item.id} item={item} now={now} underTeam />
      ))}
    </div>
  );
}

export function TeamNewsView({
  items,
  teamId,
  now,
}: {
  items: readonly TodayNewsItem[];
  teamId: number;
  now?: number | undefined;
}) {
  const matches = teamNewsByMatch(items, teamId);
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6" data-testid="team-news">
      {matches.map(({ match, items: own }) => {
        const id = String(match.fixture_id);
        const known = own.filter((e) => !FEW.has(e.item.status));
        const rumours = own.filter((e) => e.item.status === "RUMOR");
        return (
          <section key={id} className="min-w-0 space-y-2.5" data-testid="team-news-match">
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: id }}
              hash="news"
              className="flex min-h-11 items-center justify-between gap-3 hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <span className="min-w-0">
                <span className="block text-sm font-semibold">
                  <MatchLine match={match} size={18} />
                </span>
                <span className="block text-caption text-muted-foreground">
                  {competitionOf(match)} · {formatKickoff(match.kickoff_at)}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
            {known.length > 0 ? <News items={known} fixtureId={id} now={now} /> : null}
            {rumours.length > 0 ? (
              <details className="group" open={known.length === 0} data-testid="team-news-rumours">
                <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 text-sm font-semibold text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
                  <ChevronRight
                    aria-hidden
                    className="h-4 w-4 shrink-0 transition-transform group-open:rotate-90"
                  />
                  {translate("match.news.group.rumor")}{" "}
                  <span className="numeric font-normal">{rumours.length}</span>
                </summary>
                <div className="space-y-2.5 pt-1">
                  <p className="text-caption leading-snug text-subtle-foreground">
                    {translate("match.news.rumorNote")}
                  </p>
                  <News items={rumours} fixtureId={id} told="RUMOR" now={now} />
                </div>
              </details>
            ) : null}
          </section>
        );
      })}
    </div>
  );
}

/** The stories shown before «Ver más noticias»: under them is who plays the team's next match. */
const STORIES = 4;

/** The stories of the last thirty days that name the team, the newest first. */
function TeamStories({ list, now }: { list: ReturnType<typeof useStoryList>; now: number }) {
  const [all, setAll] = useState(false);
  if (list.lines.length === 0) return null;
  const shown = all ? list.lines : list.lines.slice(0, STORIES);
  const more = shown.length < list.lines.length ? () => setAll(true) : list.more;
  return (
    <div className="mx-auto w-full max-w-3xl">
      <Block title={ts("stories.title")} testId="team-stories">
        <StoryList lines={shown} now={now} />
        {more ? (
          <button
            type="button"
            onClick={more}
            disabled={list.loading}
            className={buttonVariants({ variant: "secondary", block: true })}
            data-testid="team-stories-more"
          >
            {ts("stories.older")}
          </button>
        ) : null}
      </Block>
    </div>
  );
}

export function TeamNewsTab({ teamId, name }: { teamId: number; name: string }) {
  const open = useAuth().user?.news_feed === true;
  const stories = useStoryList({ team: teamId });
  const q = useQuery({
    queryKey: ["v1", "news-feed", "team", teamId],
    queryFn: () => v1.newsFeed({ team: teamId }),
    enabled: open,
    retry: false,
    staleTime: 5 * 60_000,
  });
  const gone = q.error instanceof LiveApiError && q.error.status === 404;
  if (open && (q.isPending || stories.pending)) return <SkeletonCards count={2} />;
  if (q.isError && !gone)
    return (
      <Card>
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  const items = q.data?.data?.items ?? [];
  const own = <TeamStories list={stories} now={Date.now()} />;
  if (teamNewsByMatch(items, teamId).length === 0)
    return stories.lines.length > 0 ? (
      own
    ) : (
      <Card className="p-4">
        <EmptyState
          icon={<Newspaper aria-hidden className="h-5 w-5" />}
          title={t("teamtable.news.none", { team: name })}
          body={t("teamtable.news.noneBody")}
          action={
            open ? (
              <Link
                to="/news"
                className="inline-flex min-h-11 items-center text-sm font-semibold text-primary hover:underline"
              >
                {t("teamtable.news.all")}
              </Link>
            ) : undefined
          }
        />
      </Card>
    );
  return (
    <div className="flex flex-col gap-6">
      {own}
      <TeamNewsView items={items} teamId={teamId} />
    </div>
  );
}
