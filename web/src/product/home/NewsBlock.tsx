/**
 * Inicio's «Noticias» (plan UX, A10; plan de Inicio, 3.3; UX-506): one short list - the news of the matches of the reader's teams and leagues
 * first, two at most, each with why it is theirs («Sigues a Nacional», «Tu liga»), then the ones that matter most of the rest. Each
 * says its level, its match, its headline and one sentence, and opens the match on its Noticias, where the whole card and its
 * sources are. «Confirmado» is the server's word: an official source or two distinct outlets. A rumour, at most one, wears its
 * «Rumor» chip like on the match's page.
 *
 * Like «En vivo ahora» and «Próximos partidos», the block only shows with content: nothing while it loads, if it cannot be read,
 * when the owner turned the news off or when there is none - the page never fills it with generic news.
 */
import { Link } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import { Newspaper } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { formatKickoff, getTimeZone } from "@/lib/time";
import type { Envelope } from "@/lib/api/v1/types";
import type { TodayNews } from "@/lib/api/v1/types_news";
import { WhyChip } from "@/product/favorites/WhyChip";
import { StatusChip } from "@/product/news/NewsCard";
import { homeNews, summaryLang, told } from "@/product/news/news";
import { Card, SectionHeader } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";

export type TodayNewsQuery = UseQueryResult<Envelope<TodayNews | null>>;

/** The reader's own at most, and all of them; a phone shows one less. */
const MINE = 2;
const SHOWN = 4;

function itemsOf(query: TodayNewsQuery | null): TodayNews["items"] {
  const body = query?.data;
  return body && body.status === "ok" && body.data ? body.data.items : [];
}

/** The list: the reader's own first, then the rest of the general one, each piece of news once. */
export function newsOf(
  mine: TodayNews["items"],
  general: TodayNews["items"],
): { entry: TodayNews["items"][number]; own: boolean }[] {
  const own = homeNews(mine, MINE);
  const seen = new Set(own.map((x) => `${x.match.fixture_id}-${x.item.id}`));
  const rest = homeNews(
    general.filter((x) => !seen.has(`${x.match.fixture_id}-${x.item.id}`)),
    SHOWN - own.length,
  );
  return [
    ...own.map((entry) => ({ entry, own: true })),
    ...rest.map((entry) => ({ entry, own: false })),
  ];
}

export function NewsBlock({
  mine,
  general,
  now,
}: {
  /** The reader's own (GET /today/news); null while their leagues and teams are the suggested ones. */
  mine: TodayNewsQuery | null;
  /** The same for everyone (`scope=general`, or the only answer there is). */
  general: TodayNewsQuery;
  now: number;
}) {
  const shown = newsOf(itemsOf(mine), itemsOf(general));
  if (shown.length === 0) return null;
  return (
    <section data-testid="home-news">
      <SectionHeader
        title={t("home.news.title")}
        icon={<Newspaper aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        action={{ label: t("home.news.all"), to: "/news" }}
      />
      <Card className="mt-3 overflow-hidden">
        <ul className="divide-y divide-border/70" data-testid="home-news-list">
          {shown.map(({ entry: { match, item }, own }, i) => {
            const claim = item.claims[0];
            const { title, body } = told(item);
            return (
              <li
                key={`${match.fixture_id}-${item.id}`}
                className={cn(i >= SHOWN - 1 && "max-sm:hidden")}
              >
                <Link
                  to="/matches/$fixtureId"
                  params={{ fixtureId: String(match.fixture_id) }}
                  hash="news"
                  data-testid="home-news-row"
                  className="block space-y-1 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
                >
                  <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
                    <StatusChip status={item.status} />
                    <span className="min-w-0 break-words" data-testid="home-news-match">
                      {t("home.news.match", {
                        home: match.home,
                        away: match.away,
                        when: formatKickoff(match.kickoff_at, getTimeZone(), now),
                      })}
                    </span>
                  </span>
                  <span className="block text-sm font-semibold leading-snug">
                    {whole(title)}
                  </span>
                  {body && claim ? (
                    <span
                      className="block text-caption leading-snug text-muted-foreground"
                      lang={summaryLang(claim)}
                      data-testid="home-news-summary"
                    >
                      {whole(body)}
                    </span>
                  ) : null}
                  {own && match.followed ? (
                    <span className="flex">
                      <WhyChip why={match.followed} testId="home-news-why" className="text-micro" />
                    </span>
                  ) : null}
                </Link>
              </li>
            );
          })}
        </ul>
      </Card>
    </section>
  );
}
