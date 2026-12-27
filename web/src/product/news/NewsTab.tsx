/**
 * NOTICIAS, the Match Center's section (plan UX, A10; sections 25 and 27): what PrediGol Intelligence found and verified in
 * the press about the match, as cards with their seven elements - each team's under its crest and, in it, who plays first, then the
 * coach and the squad, then what they say (UX-496, lámina 15); the rumours and the outdated last, folded. With more than one topic a
 * row of chips shows only the one the reader wants. No coverage is said with the plan's exact sentence; the owner having turned the news off
 * is said too, never hidden; a failure shows its reference and a retry. Reading only: no visit searches the web or calls an AI.
 * From IA-016 the header says when the match was last searched and how many pages were read, and an empty list tells «not searched yet»
 * from «searched, nothing found».
 */
import { Loading } from "@/components/system/Loading";
import { MatrixNotes } from "@/product/shared/matrixModules";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { MatchStoriesView } from "./MatchStories";
import { stories } from "./storiesApi";
import { useAuth } from "@/lib/auth/AuthProvider";
import type { NewsItem, NewsStatus } from "@/lib/api/v1/types_news";
import { ChevronRight, Newspaper } from "lucide-react";
import { t } from "@/lib/i18n";
import { track } from "@/lib/track";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import type { MatchCtx } from "@/product/match/context";
import { TeamLogo } from "@/components/football/Logos";
import { NewsCard } from "./NewsCard";
import { SectionChips } from "./SectionChips";
import { type NewsTopic, emptyText, layoutOfTab, onePerPlayer, searchLine, whoPlays } from "./news";
import { Unheard } from "./Unheard";
import { WhoPlays } from "./WhoPlays";
import { useNews, useTeamNews, type NewsLoad, type TeamNews } from "./useNews";

function Frame({
  children,
  count,
  search,
}: {
  children: ReactNode;
  count?: number;
  search?: string | null;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      data-testid="match-news"
      className="min-w-0 rounded-xl border border-border bg-card"
    >
      <header className="flex items-start justify-between gap-3 px-4 pt-3.5">
        <div className="min-w-0">
          <h2
            id={id}
            className="flex items-center gap-2 font-display text-[0.95rem] font-bold uppercase tracking-[0.08em]"
          >
            <Newspaper aria-hidden className="h-4 w-4 shrink-0 text-primary" />
            <span className="min-w-0 break-words">{t("match.news.title")}</span>
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground">{t("match.news.note")}</p>
          {search ? (
            <p className="mt-0.5 text-caption text-subtle-foreground" data-testid="news-search">
              {search}
            </p>
          ) : null}
        </div>
        {count ? (
          <span className="shrink-0 text-caption text-subtle-foreground" data-testid="news-count">
            {t("match.news.count", { count })}
          </span>
        ) : null}
      </header>
      <div className="space-y-5 px-4 pb-4 pt-3">{children}</div>
    </section>
  );
}

/** A side of the match, as its heading draws it. */
export interface TabTeam {
  name: string;
  logo_url?: string | null | undefined;
}

const GRID = "grid items-start gap-2.5 md:grid-cols-2";

/**
 * One team's news under its crest (UX-496, lámina 15): who plays first, in one list (UX-509), then a card for each of the rest. A team
 * nobody writes about says so, beside the other's.
 */
function Side({
  side,
  team,
  items,
  fixtureId,
  told,
  now,
}: {
  side: "home" | "away";
  team: TabTeam;
  items: NewsItem[];
  fixtureId: string | null;
  /** The level the group's title says already. */
  told?: NewsStatus | undefined;
  now?: number | undefined;
}) {
  const { groups, rest } = whoPlays(items);
  return (
    <section
      className="min-w-0 space-y-2.5"
      data-testid={told ? `news-side-${side}-${told.toLowerCase()}` : `news-side-${side}`}
    >
      <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold">
        <TeamLogo src={team.logo_url} name={team.name} size={24} />
        <span className="min-w-0 break-words">{team.name}</span>
        <span className="numeric text-caption font-normal text-subtle-foreground">
          {items.length}
        </span>
      </h3>
      {items.length ? (
        <>
          <WhoPlays groups={groups} fixtureId={fixtureId} told={told} now={now} />
          {rest.map((item) => (
            <NewsCard key={item.id} item={item} now={now} underTeam />
          ))}
        </>
      ) : (
        <p className="text-sm text-muted-foreground" data-testid="news-side-empty">
          {t("match.news.sideEmpty", { team: team.name })}
        </p>
      )}
    </section>
  );
}

/**
 * The rumours or the outdated of both sides, labelled: folded when there is something verified above them. Each side's under its crest
 * too, who plays in one list (UX-509): most of what the press says before a match is a rumour of who is out, and twenty of them were
 * twenty cards.
 */
function Apart({
  group,
  items,
  sides,
  fixtureId,
  folded,
  now,
}: {
  group: "rumor" | "outdated";
  items: NewsItem[];
  sides: ReadonlyArray<{ side: "home" | "away"; team: TabTeam }>;
  fixtureId: string | null;
  folded: boolean;
  now?: number | undefined;
}) {
  if (!items.length) return null;
  const placed = sides
    .map((s) => ({ ...s, items: items.filter((i) => i.team?.side === s.side) }))
    .filter((s) => s.items.length > 0);
  const loose = items.filter((i) => !placed.some((s) => s.side === i.team?.side));
  const title = (
    <>
      {t(`match.news.group.${group}`)}{" "}
      <span className="numeric ml-0.5 text-subtle-foreground">{items.length}</span>
    </>
  );
  const cards = (
    <>
      {group === "rumor" ? (
        <p
          className="text-caption leading-snug text-subtle-foreground"
          data-testid="news-rumor-note"
        >
          {t("match.news.rumorNote")}
        </p>
      ) : null}
      {loose.length ? (
        <div className={GRID}>
          {loose.map((item) => (
            <NewsCard key={item.id} item={item} now={now} />
          ))}
        </div>
      ) : null}
      {placed.length ? (
        <div className="grid items-start gap-5 md:grid-cols-2 md:gap-4">
          {placed.map((s) => (
            <Side
              key={s.side}
              side={s.side}
              team={s.team}
              items={s.items}
              fixtureId={fixtureId}
              told={group === "rumor" ? "RUMOR" : "OUTDATED"}
              now={now}
            />
          ))}
        </div>
      ) : null}
    </>
  );
  if (!folded)
    return (
      <section className="space-y-2.5" data-testid={`news-group-${group}`}>
        <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
          {title}
        </h3>
        {cards}
      </section>
    );
  return (
    <details className="group space-y-2.5" data-testid={`news-group-${group}`}>
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="h-3.5 w-3.5 shrink-0 transition-transform group-open:rotate-90"
        />
        {title}
      </summary>
      <div className="space-y-2.5 pt-1">{cards}</div>
    </details>
  );
}

/** AP-P11 (a): the match has no news of its own - the latest of each side, with its date, never «no hay noticias» while they exist. */
function TeamLatest({ sides, now }: { sides: TeamNews[]; now?: number | undefined }) {
  return (
    <div className="space-y-4" data-testid="news-team-latest">
      <p className="text-sm text-muted-foreground" data-testid="news-team-latest-note">
        {t("match.news.teamLatest.note")}
      </p>
      {sides
        .filter((s) => s.items.length > 0)
        .map((s) => (
          <section key={s.team} className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">
              {t("match.news.teamLatest.of", { team: s.team })}
            </h3>
            <div className="space-y-2.5">
              {s.items.map((item) => (
                <NewsCard key={item.id} item={item} now={now} />
              ))}
            </div>
          </section>
        ))}
    </div>
  );
}

/** The section from an answer of the API (apart from the query, so a test can render it from a fixture). */
export function NewsView({
  load,
  now,
  teams,
  teamNews = [],
  fixtureId = null,
}: {
  load: NewsLoad;
  now?: number | undefined;
  /** The match, when each of its news has a page to open (FBI_NEWS_FEED). */
  fixtureId?: string | null;
  /** The two sides with their crests; without them, the names the news carry. */
  teams?: { home: TabTeam; away: TabTeam };
  /** The latest news of each side, shown when the match has none of its own (AP-P11). */
  teamNews?: TeamNews[];
}) {
  const [wanted, setWanted] = useState<NewsTopic | null>(null);
  if (load.status === "pending") {
    return (
      <Frame>
        <Loading className="space-y-3">
          <SkeletonBlock className="h-24" />
          <SkeletonBlock className="h-24" />
        </Loading>
      </Frame>
    );
  }
  if (load.status === "error") {
    return (
      <Frame>
        <ErrorState error={load.error} onRetry={load.retry} className="py-5" />
      </Frame>
    );
  }
  const { envelope } = load;
  if (envelope.status === "not_available" || !envelope.data) {
    return (
      <Frame>
        <p
          className="text-sm text-muted-foreground"
          data-empty-state
          data-testid="news-unavailable"
        >
          {t("match.news.unavailable")}
        </p>
      </Frame>
    );
  }
  // each player once, in the surest version there is of him (UX-509)
  const items = onePerPlayer(envelope.data.items, (i) => i);
  const search = envelope.data.search;
  const searched = searchLine(search, now);
  const unheard = envelope.data.carried;
  if (!items.length && teamNews.some((s) => s.items.length > 0)) {
    return (
      <Frame search={searched}>
        <TeamLatest sides={teamNews} now={now} />
        <Unheard list={unheard} teams={teams} folded />
      </Frame>
    );
  }
  if (!items.length) {
    return (
      <Frame search={search?.searched === "yes" ? searched : null}>
        <p
          className="text-sm text-muted-foreground"
          data-empty-state
          data-testid="news-empty"
          data-searched={search?.searched ?? "unknown"}
        >
          {emptyText(search)}
        </p>
        <Unheard list={unheard} teams={teams} folded={false} />
      </Frame>
    );
  }
  const layout = layoutOfTab(items, wanted);
  const named = (side: "home" | "away"): TabTeam | null => {
    const team = items.find((i) => i.team?.side === side)?.team;
    return teams?.[side] ?? (team ? { name: team.name } : null);
  };
  const [home, away] = [named("home"), named("away")];
  const both = [
    ...(home ? [{ side: "home" as const, team: home }] : []),
    ...(away ? [{ side: "away" as const, team: away }] : []),
  ];
  const sides = layout.home.length + layout.away.length > 0;
  // The rumours and the outdated fold away when there is something verified above them, so the page opens on what is confirmed or
  // probable; open when they are all there is (a page of folded groups reads as empty).
  const folded = sides || layout.match.length > 0;
  return (
    <Frame count={items.length} search={searched}>
      {layout.topics.length > 1 ? (
        <SectionChips
          label={t("match.news.topics.label")}
          testId="news-topics"
          options={[
            { key: "all", label: t("match.news.topics.all"), count: items.length },
            ...layout.topics.map(({ topic, count }) => ({
              key: topic,
              label: t(`match.news.topics.${topic}`),
              count,
            })),
          ]}
          value={layout.topic ?? "all"}
          onChange={(key) => setWanted(key === "all" ? null : (key as NewsTopic))}
        />
      ) : null}
      {layout.match.length ? (
        <section className="space-y-2.5" data-testid="news-side-match">
          <h3 className="text-sm font-semibold">
            {t("match.news.ofMatch")}{" "}
            <span className="numeric text-caption font-normal text-subtle-foreground">
              {layout.match.length}
            </span>
          </h3>
          <div className={GRID}>
            {layout.match.map((item) => (
              <NewsCard key={item.id} item={item} now={now} underTeam />
            ))}
          </div>
        </section>
      ) : null}
      {sides ? (
        <div className="grid items-start gap-5 md:grid-cols-2 md:gap-4" data-testid="news-sides">
          {home ? (
            <Side side="home" team={home} items={layout.home} fixtureId={fixtureId} now={now} />
          ) : null}
          {away ? (
            <Side side="away" team={away} items={layout.away} fixtureId={fixtureId} now={now} />
          ) : null}
        </div>
      ) : null}
      {/* who may still be out goes with who plays, not with a statement or a signing */}
      {layout.topic === null || layout.topic === "plays" ? (
        <Unheard list={unheard} teams={teams} folded={folded} />
      ) : null}
      {(["rumor", "outdated"] as const).map((group) => (
        <Apart
          key={group}
          group={group}
          items={layout[group]}
          sides={both}
          fixtureId={fixtureId}
          folded={folded}
          now={now}
        />
      ))}
    </Frame>
  );
}

/** The Noticias tab: counts as the reader opening the match's news (news_opened), once per match. */
export function NewsTab({ ctx }: { ctx: MatchCtx }) {
  const load = useNews(ctx.fixtureId);
  const counted = useRef<string | null>(null);
  useEffect(() => {
    if (load.status === "success" && counted.current !== ctx.fixtureId) {
      counted.current = ctx.fixtureId;
      track("news_opened", { match_id: Number(ctx.fixtureId) });
    }
  }, [load.status, ctx.fixtureId]);
  const user = useAuth().user;
  const v2 = user?.news_v2 === true;
  const empty =
    load.status === "success" &&
    load.envelope.status !== "not_available" &&
    !!load.envelope.data &&
    load.envelope.data.items.length === 0;
  const teamNews = useTeamNews(
    [
      { id: ctx.match.home.id, name: ctx.match.home.name },
      { id: ctx.match.away.id, name: ctx.match.away.name },
    ],
    empty && user?.news_feed === true,
  );
  // the unified stories (FBI_NEWS_V2, AP-N04): when the server has any for this match they lead the tab, the cards as they were below
  const storiesOn = user?.news_feed === true && v2;
  const storyQuery = useQuery({
    queryKey: ["v1", "stories", "match", ctx.fixtureId],
    queryFn: () => stories.match(ctx.fixtureId),
    enabled: storiesOn,
    retry: false,
  });
  const match = storyQuery.data?.data?.match;
  return (
    <div className="space-y-4">
      {/* PM-14-04 (FBI_MATRIX_NEWS, show or on): one note when the line-ups or the referee the cards lean on are not complete. */}
      <MatrixNotes module="news" fixtureId={ctx.fixtureId} />
      {storiesOn && match && "stories" in match ? (
        <MatchStoriesView
          data={match}
          teams={[
            { id: ctx.match.home.id, name: ctx.match.home.name },
            { id: ctx.match.away.id, name: ctx.match.away.name },
          ]}
        />
      ) : null}
      <NewsView
        load={load}
        teams={{ home: ctx.match.home, away: ctx.match.away }}
        teamNews={teamNews}
        fixtureId={user?.news_feed === true ? ctx.fixtureId : null}
      />
    </div>
  );
}
