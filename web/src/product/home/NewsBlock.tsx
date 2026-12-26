/**
 * Inicio's «Noticias» as a summary (plan UX, A10; plan de Inicio, 3.3): the server's best few - three in the general layer,
 * two for the reader's own teams and leagues («Para ti», `mine`) -, each card with its seven elements, the way to the match's
 * Noticias and, in «Para ti», why the match is theirs («Sigues a Nacional», «Tu liga»). «Confirmado» is the server's word: an
 * official source or two distinct outlets. A rumour, at most one, wears its «Rumor» chip like on the match's page. Like
 * «Partidos relevantes» and «Qué se juega», the block only shows with content: nothing while it loads, if it cannot be read,
 * when the owner turned the news off or when there is none - the page never fills it with generic news.
 */
import { Link } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import { ChevronRight, Newspaper } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { formatTime } from "@/lib/time";
import type { Envelope } from "@/lib/api/v1/types";
import type { TodayNews } from "@/lib/api/v1/types_news";
import { WhyChip } from "@/product/favorites/WhyChip";
import { NewsCard, StatusChip } from "@/product/news/NewsCard";
import { homeNews, summaryLang, told } from "@/product/news/news";
import { SectionHeader } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";

export type TodayNewsQuery = UseQueryResult<Envelope<TodayNews | null>>;

export function NewsBlock({
  query,
  now,
  mine = false,
  compact = false,
}: {
  query: TodayNewsQuery;
  now: number;
  /** At a desk's side column (sheet I06, maqueta 01): each item as its status, its headline and its match, no card. */
  compact?: boolean;
  /** «Para ti»: the reader's own news (two). Otherwise the general layer's (three). */
  mine?: boolean;
}) {
  const body = query.data;
  if (!body || body.status !== "ok" || !body.data) return null;
  const shown = homeNews(body.data.items, mine ? 2 : 3);
  if (shown.length === 0) return null;
  // An API from before B2 says nothing: those were the suggested ones.
  const suggested = body.data.suggested ?? true;
  return (
    <section data-testid={mine ? "home-news-mine" : "home-news"}>
      <SectionHeader
        title={t("home.news.title")}
        subtitle={t(suggested ? "home.news.subtitle" : "home.news.subtitleMine")}
        icon={<Newspaper aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        titleTo="/news"
      />
      {query.dataUpdatedAt ? (
        <p className="mt-1 text-caption text-subtle-foreground" data-testid="block-updated">
          {t("home.today.updated", { time: formatTime(query.dataUpdatedAt) })}
        </p>
      ) : null}
      <ul
        className={cn(
          "mt-3 grid grid-cols-1 gap-2.5",
          compact
            ? "divide-y divide-border/70 rounded-card border border-border bg-card px-4 [&>li]:py-3"
            : "@3xl:grid-cols-2",
        )}
        data-testid="home-news-list"
      >
        {shown.map(({ match, item }, i) => {
          const claim = item.claims[0];
          const { title, body: rest } = told(item);
          return (
            <li
              key={`${match.fixture_id}-${item.id}`}
              // A phone shows the two best headlines (plan de Inicio, 4.1); the third is for the tablet and up.
              className={cn("min-w-0 space-y-1.5", i >= 2 && "max-sm:hidden")}
            >
              <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                <Link
                  to="/matches/$fixtureId"
                  params={{ fixtureId: String(match.fixture_id) }}
                  hash="news"
                  data-testid="home-news-match"
                  className="tap-y relative flex min-w-0 items-center gap-1 text-caption font-medium text-muted-foreground hover:text-foreground"
                >
                  <span className="min-w-0 break-words">
                    {t("home.news.match", {
                      home: match.home,
                      away: match.away,
                      time: formatTime(match.kickoff_at),
                    })}
                  </span>
                  <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0" />
                </Link>
                {/* Second audit: the level - Confirmado, Probable, Rumor - beside the match's title. */}
                <StatusChip status={item.status} />
                {!suggested && match.followed ? (
                  <WhyChip
                    why={match.followed}
                    testId="home-news-why"
                    className="max-w-[45%] text-micro"
                  />
                ) : null}
              </div>
              {compact ? (
                <div className="space-y-1" data-testid="home-news-compact">
                  <p className="text-sm font-semibold leading-snug">{whole(title)}</p>
                  {rest && claim ? (
                    <p
                      className="text-caption leading-snug text-muted-foreground"
                      lang={summaryLang(claim)}
                      data-testid="home-news-summary"
                    >
                      {whole(rest)}
                    </p>
                  ) : null}
                </div>
              ) : (
                <NewsCard item={item} now={now} noStatus />
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
