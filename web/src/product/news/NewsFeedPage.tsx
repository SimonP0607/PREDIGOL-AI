/**
 * Noticias as a section (plan maestro UX/UI 2026, decision 2; sheets N01 to N03; UX-509): the news the matches already show, of the
 * matches not yet over - each with its sources and how certain it is -, together by match, the reader's own first, each match whole and
 * each player once. One row chooses a topic, the same ones a match's Noticias have; a search with its filters (maqueta 10) looks over
 * every news item there is. Read only: GET /news, behind FBI_NEWS_FEED. Without items it says so: nothing is filled in.
 *
 * Over them, while FBI_NEWS_V2 is on, «Actualidad» (UX-552): the news of football that is of no match - a signing, a coach who goes, a
 * sanction -, the few that are worth stopping for (IA-585). With them the page opens; without them it is the one it was.
 */
import { useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, Newspaper } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import type { NewsFeed } from "@/lib/api/v1/types_news";
import type { StoryCard } from "@/lib/api/v1/types_stories";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { useDebounced } from "@/lib/useDebounced";
import { cn } from "@/lib/utils";
import { EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { Block, LeadCard, Legend, MatchNewsCard, SearchBox, Timeline } from "./FrontParts";
import { SectionChips } from "./SectionChips";
import { type Entry, type Section, byMatch, each, leadOf, stamp, topicsOf } from "./front";
import { t as tf } from "./frontText";
import { type NewsTopic, TOPICS, ownHeadline, topicOf } from "./news";
import { type StoryLine, headlineOf } from "./stories";
import { StoriesBlock, StoryLead, StoryList } from "./StoryParts";
import { t as ts } from "./storyText";
import { useStoriesFront, useStoryList } from "./useStories";
import {
  type Find,
  EMPTY_FIND,
  activeCount,
  cleared,
  facetsOf,
  findEntries,
  isFinding,
  widenings,
  widerRange,
} from "./find";
import {
  AppliedChips,
  ExpandRange,
  FilterSheet,
  NoResults,
  ResultsLine,
  SortToggle,
} from "./FindParts";

/** Matches of a page, each with all its news: of a page of news, a team with eight absences showed two (UX-509). */
const PAGE = 10;
/** What a search, a filter or a topic looks over is everything there is, asked once the reader wants it: 50 matches at a time. */
const WHOLE = { page: 50, pages: 8 };

/** The page by match is a way of laying out the feed the reader already has; a search, a filter or «Solo lo que sigo» is a plain list. */
export function withFront(find: Find, mine: boolean): boolean {
  return !isFinding(find, mine);
}

/** Every news item there is. */
async function readAll(mine: boolean): Promise<Entry[]> {
  const items: Entry[] = [];
  let offset: number | null = 0;
  for (let n = 0; offset !== null && n < WHOLE.pages; n += 1) {
    const page: NewsFeed | null = (
      await v1.newsFeed({ mine, by: "match", offset, limit: WHOLE.page })
    ).data;
    items.push(...(page?.items ?? []));
    offset = page?.next_offset ?? null;
  }
  return items;
}

/** The matches of a list, two columns where they fit; each card is as tall as its news. */
function Matches({ items, now }: { items: readonly Entry[]; now: number }) {
  const groups = byMatch(items);
  return (
    <div
      className={cn(
        "columns-1 gap-4 [&>*]:mb-4 [&>*]:break-inside-avoid",
        groups.length > 1 && "md:columns-2",
      )}
    >
      {groups.map((group) => (
        <MatchNewsCard key={group.match.fixture_id} group={group} now={now} />
      ))}
    </div>
  );
}

/** Everything: what opens the page, the matches of the reader's own teams and leagues, and the rest, each match once. */
function Front({
  pages,
  suggested,
  opened,
  now,
}: {
  /** The news as they came, a page of matches at a time: another page goes under the ones being read, and moves none of them. */
  pages: ReadonlyArray<readonly Entry[]>;
  /** The reader follows nothing: what the matches carry as followed is not theirs. */
  suggested: boolean;
  /** The news of football opened the page already. */
  opened: boolean;
  now: number;
}) {
  const lead = opened ? null : leadOf(pages.flat());
  const split = (own: boolean) =>
    pages
      .map((page) =>
        page.filter(
          (e) =>
            (!suggested && e.match.followed !== null) === own &&
            (e.item.id !== lead?.item.id || e.match.fixture_id !== lead.match.fixture_id),
        ),
      )
      .filter((page) => page.length > 0);
  const [own, rest] = [split(true), split(false)];
  return (
    <div className="flex flex-col gap-6" data-testid="news-front">
      {lead ? <LeadCard entry={lead} now={now} /> : null}
      {own.length > 0 ? (
        <Block
          title={tf("newsfront.mine.title")}
          testId="news-front-mine"
          action={
            <Link
              to="/profile/$section"
              params={{ section: "football" }}
              className="tap-y relative inline-flex items-center gap-0.5 text-caption font-semibold text-primary hover:underline"
            >
              {tf("newsfront.mine.manage")}
              <ChevronRight aria-hidden className="h-3.5 w-3.5" />
            </Link>
          }
        >
          {own.map((page, i) => (
            <Matches key={i} items={page} now={now} />
          ))}
        </Block>
      ) : null}
      {rest.length > 0 ? (
        <Block title={tf("newsfront.matches.title")} testId="news-front-matches">
          {rest.map((page, i) => (
            <Matches key={i} items={page} now={now} />
          ))}
        </Block>
      ) : null}
    </div>
  );
}

/** The news of one topic: who plays by match, what is said, what changes and the rest by time. */
function TopicView({
  topic,
  items,
  now,
}: {
  topic: NewsTopic;
  items: readonly Entry[];
  now: number;
}) {
  const shown = items.filter((e) => topicOf(e.item) === topic);
  return (
    <div data-testid="news-section-view">
      {topic === "plays" ? (
        <Matches items={shown} now={now} />
      ) : (
        <Timeline entries={[...shown].sort((a, b) => stamp(b) - stamp(a))} now={now} />
      )}
    </div>
  );
}

/** Whether a match's news is one of the stories the page tells over the matches: the server gives both the same title. */
export function toldAbove(e: Entry, stories: ReadonlyArray<StoryCard | null>): boolean {
  const own = ownHeadline(e.item);
  return own !== null && stories.some((c) => c && headlineOf(c)?.text === own);
}

/** The stories of a search or of the reader's teams, over the matches' news. */
function GeneralFound({ lines, now }: { lines: readonly StoryLine[]; now: number }) {
  if (lines.length === 0) return null;
  return (
    <Block title={ts("stories.title")} testId="news-general-found">
      <StoryList lines={lines} now={now} wide />
    </Block>
  );
}

/** The news of football further back than the front page goes. */
const BACK_DAYS = 14;

/** «Actualidad» on its own: the ones of the front page and, under them, the ones before. */
function General({ front, now }: { front: ReturnType<typeof useStoriesFront>; now: number }) {
  const since = `${new Date(now - BACK_DAYS * 864e5).toISOString().slice(0, 10)}T00:00:00Z`;
  const list = useStoryList({ since });
  const shown = new Set([front.lead, ...front.rest].map((c) => c?.id));
  const before = list.lines.filter((l) => !shown.has(l.id));
  return (
    <div className="flex flex-col gap-4" data-testid="news-general-section">
      {front.lead ? <StoryLead card={front.lead} now={now} /> : null}
      {front.rest.length > 0 ? <StoryList lines={front.rest} now={now} wide /> : null}
      {before.length > 0 ? <StoryList lines={before} now={now} wide /> : null}
      {list.more ? (
        <button
          type="button"
          onClick={list.more}
          disabled={list.loading}
          className={buttonVariants({ variant: "secondary", block: true })}
          data-testid="news-general-older"
        >
          {ts("stories.older")}
        </button>
      ) : null}
    </div>
  );
}

export function NewsFeedPage() {
  const open = useAuth().user?.news_feed === true;
  const front = useStoriesFront();
  const general = front.lead !== null || front.rest.length > 0;
  const [mine, setMine] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [find, setFind] = useState<Find>(EMPTY_FIND);
  const [section, setSection] = useState<Section>("all");
  const finding = isFinding(find, mine);
  const filters = activeCount(find, mine);
  const own = !finding && section === "mine";
  const q = useInfiniteQuery({
    queryKey: ["v1", "news-feed", "match", own],
    queryFn: ({ pageParam }) =>
      v1.newsFeed({ mine: own, by: "match", offset: pageParam, limit: PAGE }),
    initialPageParam: 0,
    getNextPageParam: (last) => last.data?.next_offset ?? undefined,
    enabled: open,
    refetchInterval: 5 * 60_000,
  });
  // a search, a filter or a topic looks over every match, not over the ones on the page
  const topic = section === "all" || section === "mine" || section === "general" ? null : section;
  const looking = finding || topic !== null;
  const all = useQuery({
    queryKey: ["v1", "news-feed", "whole", mine],
    queryFn: () => readAll(mine),
    enabled: open && (looking || filtersOpen),
    staleTime: 5 * 60_000,
  });
  const feed = q.data?.pages[0]?.data ?? null;
  // a story the server carried to a team's next match too is told once, over the matches
  const pages = (q.data?.pages ?? []).map((p) =>
    each(p.data?.items ?? []).filter((e) => !toldAbove(e, [front.lead, ...front.rest])),
  );
  const loaded = pages.flat();
  const everything = each(all.data ?? []);
  const items = looking ? everything : loaded;
  // of a text alone: a filter is of a match's news
  const text = useDebounced(find.query.trim(), 300);
  const byText = finding && filters === 0 && text.length > 1;
  const found = useStoryList(byText ? { q: text } : null);
  const source = looking ? all : q;
  const now = Date.now();
  const hits = findEntries(everything, find, now);
  const facets = facetsOf(everything, find, now);
  const follows =
    own ||
    front.mine.length > 0 ||
    (feed?.suggested === false && loaded.some((e) => e.match.followed !== null));
  const chips = [
    { key: "all", label: t("match.news.topics.all") },
    ...(general ? [{ key: "general", label: ts("stories.title") }] : []),
    ...(follows ? [{ key: "mine", label: tf("newsfront.sections.mine") }] : []),
    ...TOPICS.filter((x) => x === topic || topicsOf(loaded).some((y) => y.topic === x)).map(
      (x) => ({ key: x, label: t(`match.news.topics.${x}`) }),
    ),
  ];
  const left = (feed?.matches ?? 0) - new Set(loaded.map((e) => e.match.fixture_id)).size;
  const wider = find.range !== "all" ? widerRange(items, find, now) : null;
  const none = (
    <EmptyState
      icon={<Newspaper aria-hidden className="h-6 w-6" />}
      title={t(mine ? "match.newsFeed.emptyFilter" : "match.newsFeed.empty")}
      body={t("match.newsFeed.emptyBody")}
    />
  );
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4" data-testid="news-feed">
      <PageTitle
        title={finding ? tf("newsfront.find.title") : t("match.newsFeed.title")}
        subtitle={
          <>
            {general ? ts("stories.subtitle") : t("match.newsFeed.subtitle")}{" "}
            {q.dataUpdatedAt > 0 ? (
              <span className="whitespace-nowrap" data-testid="news-updated">
                {tf("newsfront.updated", { when: formatRelative(q.dataUpdatedAt, now) })}
              </span>
            ) : null}
          </>
        }
      />
      {!open ? (
        <EmptyState
          icon={<Newspaper aria-hidden className="h-6 w-6" />}
          title={t("match.newsFeed.closed")}
        />
      ) : (
        <>
          <SearchBox
            value={find.query}
            onChange={(query) => setFind({ ...find, query })}
            filters={filters}
            filtersOpen={filtersOpen}
            onFilters={() => setFiltersOpen((v) => !v)}
          />
          {filtersOpen ? (
            <FilterSheet
              find={find}
              facets={facets}
              mine={mine}
              shown={all.data ? hits.length : (feed?.total ?? 0)}
              onChange={setFind}
              onMine={setMine}
              onClose={() => setFiltersOpen(false)}
            />
          ) : null}
          {withFront(find, mine) ? (
            chips.length > 2 || section !== "all" ? (
              <SectionChips
                label={t("match.news.topics.label")}
                options={chips}
                value={section}
                onChange={(key) => setSection(key as Section)}
              />
            ) : null
          ) : (
            <AppliedChips find={find} mine={mine} onChange={setFind} onMine={setMine} />
          )}
          {mine && feed?.suggested ? (
            <p className="px-1 text-[0.8125rem] text-muted-foreground">
              {t("match.newsFeed.mineSuggested")}
            </p>
          ) : null}
          {section === "general" && !finding ? (
            <General front={front} now={now} />
          ) : source.isPending || front.pending ? (
            <SkeletonCards count={3} />
          ) : (
            <>
              {finding ? (
                <GeneralFound lines={found.lines} now={now} />
              ) : section === "all" ? (
                <StoriesBlock lead={front.lead} rest={front.rest} now={now} />
              ) : section === "mine" ? (
                <GeneralFound lines={front.mine} now={now} />
              ) : null}
              {source.isError ? (
                <ErrorState error={source.error} onRetry={() => void source.refetch()} />
              ) : finding ? (
                hits.length > 0 ? (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <ResultsLine entries={hits} />
                      <SortToggle
                        value={find.sort}
                        onChange={(sort) => setFind({ ...find, sort })}
                      />
                    </div>
                    <Timeline entries={hits} now={now} />
                    {wider && find.range !== "all" ? (
                      <ExpandRange
                        range={find.range}
                        to={wider.to}
                        count={wider.count}
                        onExpand={() => setFind({ ...find, range: wider.to })}
                      />
                    ) : null}
                  </>
                ) : found.lines.length > 0 ? null : items.length === 0 ? (
                  none
                ) : (
                  <NoResults
                    query={find.query}
                    find={find}
                    widen={widenings(items, find, now)}
                    onChange={setFind}
                    onClear={() => {
                      setFind(cleared(find));
                      setMine(false);
                    }}
                  />
                )
              ) : items.length === 0 ? (
                none
              ) : (
                <>
                  {topic ? (
                    <TopicView topic={topic} items={items} now={now} />
                  ) : (
                    <Front
                      pages={pages}
                      suggested={feed?.suggested !== false}
                      opened={section === "all" && front.lead !== null}
                      now={now}
                    />
                  )}
                  {q.hasNextPage && !topic ? (
                    <button
                      type="button"
                      onClick={() => void q.fetchNextPage()}
                      disabled={q.isFetchingNextPage}
                      data-testid="news-feed-more"
                      className={buttonVariants({ variant: "secondary", block: true })}
                    >
                      {tf("newsfront.matches.more", { count: left })}
                    </button>
                  ) : null}
                </>
              )}
              {finding ? null : (
                <>
                  <Legend />
                  <p className="px-1 text-caption text-muted-foreground" data-testid="news-footer">
                    {tf("newsfront.footer")}
                  </p>
                </>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
