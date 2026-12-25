/**
 * Noticias as a section (plan maestro UX/UI 2026, decision 2; sheets N01 to N03): the news the matches already show, of
 * the matches not yet over - each with its match, its sources and how certain it is. The front (maqueta 08) while nobody
 * searches; a search with its filters (maqueta 10: competition, team, player, date, category, level, order, «Solo lo que sigo»)
 * over the news already loaded otherwise. Read only: GET /news, behind FBI_NEWS_FEED. Without items it says so: nothing
 * is filled in.
 */
import { useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, ListFilter, Newspaper } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import type { TodayNewsItem } from "@/lib/api/v1/types_news";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatDateLong, formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { NewsCard } from "./NewsCard";
import {
  Banner,
  Block,
  FrontHeader,
  Legend,
  LeadCard,
  MatchLine,
  Origin,
  SearchBox,
  SeeAll,
  TeamRow,
  Timeline,
} from "./FrontParts";
import { SectionChips } from "./SectionChips";
import {
  type Entry,
  type Section,
  competitionOf,
  layoutOf,
  sectionKey,
  stamp,
  topCompetitions,
} from "./front";
import { t as tf } from "./frontText";
import { t as ti } from "./itemText";
import { kindLabel } from "./news";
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

export { frontOf } from "./front";

/**
 * The editorial front (maqueta 08) is a way of laying out the feed the reader already has (GET /news, behind
 * FBI_NEWS_FEED): it uses no News v2 data, image or source, so it does not wait for FBI_NEWS_V2. It shows on the
 * unfiltered feed; a filter or «Solo lo que sigo» keeps the plain list.
 */
export function withFront(find: Find, mine: boolean): boolean {
  return !isFinding(find, mine);
}

/** The reader's own feed (the matches of the teams and leagues they follow), read once for «Tus equipos» and its section. */
function useMineFeed() {
  const q = useInfiniteQuery({
    queryKey: ["v1", "news-feed", true, "all"],
    queryFn: () => v1.newsFeed({ mine: true, status: null, offset: 0 }),
    initialPageParam: 0,
    getNextPageParam: () => undefined,
    refetchInterval: 5 * 60_000,
  });
  return q.data?.pages[0]?.data ?? null;
}

function FeedItem({ entry }: { entry: TodayNewsItem }) {
  const { match, item } = entry;
  return (
    <li data-testid="news-feed-item" data-fixture={match.fixture_id}>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.fixture_id) }}
        hash="news"
        data-testid="news-feed-match"
        className="tap-y relative mb-1.5 flex items-center gap-1.5 px-1 text-[0.8125rem] text-muted-foreground hover:text-foreground"
      >
        <span className="flex min-w-0 items-center gap-1.5">
          <span className="min-w-0 font-semibold text-foreground">
            <MatchLine match={match} />
          </span>
          <span className="min-w-0 truncate">
            · {competitionOf(match)} · {formatKickoff(match.kickoff_at)}
          </span>
        </span>
        <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0" />
      </Link>
      <NewsCard
        item={item}
        action={
          <Link
            to="/news/item/$fixtureId/$itemId"
            params={{ fixtureId: String(match.fixture_id), itemId: item.id }}
            data-testid="news-feed-open"
            className="tap-y relative inline-flex items-center gap-1 text-caption font-semibold text-primary hover:underline"
          >
            {ti("newsitem.actions.open")}
            <ChevronRight aria-hidden className="h-3 w-3" />
          </Link>
        }
      />
    </li>
  );
}

/** «Tus equipos» as a block of the front: up to three of the reader's own, each with its team's monogram. */
function MineBlock({ now }: { now: number }) {
  const feed = useMineFeed();
  if (!feed || feed.suggested || feed.items.length === 0) return null;
  return (
    <Block
      title={t("match.newsFeed.v2.mine")}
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
      <ul className="-my-1 divide-y divide-border">
        {feed.items.slice(0, 3).map((e) => (
          <TeamRow key={`${e.match.fixture_id}-${e.item.id}`} entry={e} now={now} />
        ))}
      </ul>
    </Block>
  );
}

/** Maqueta 08's front page: banner, lead, «Tus equipos», the recent ones, each competition, absences, the kinds, how to read it. */
function NewsFront({
  items,
  total,
  go,
  now,
}: {
  items: readonly Entry[];
  total: number;
  go: (s: Section) => void;
  now: number;
}) {
  const layout = layoutOf(items);
  return (
    <div className="flex flex-col gap-6" data-testid="news-front">
      {layout.banner ? <Banner entry={layout.banner} now={now} /> : null}
      {layout.lead ? (
        <section aria-label={t("match.newsFeed.v2.lead")} data-testid="news-front-lead">
          <LeadCard entry={layout.lead} now={now} />
        </section>
      ) : null}
      <MineBlock now={now} />
      {layout.recent.length > 0 ? (
        <Block
          title={t("match.newsFeed.v2.recent")}
          testId="news-front-recent"
          action={
            <SeeAll label={tf("newsfront.recent.all")} onClick={() => go({ kind: "breaking" })} />
          }
        >
          <Timeline entries={layout.recent} now={now} />
        </Block>
      ) : null}
      {layout.competitions.map((c) => (
        <Block
          key={c.name}
          title={c.name}
          testId="news-front-competition"
          action={
            <SeeAll
              label={tf("newsfront.seeAll")}
              onClick={() => go({ kind: "competition", name: c.name })}
            />
          }
        >
          <Timeline entries={c.items} now={now} />
        </Block>
      ))}
      {layout.absences.length > 0 ? (
        <Block
          title={tf("newsfront.absences.title")}
          testId="news-front-absences"
          note={tf("newsfront.absences.note")}
        >
          <Timeline entries={layout.absences} now={now} />
        </Block>
      ) : null}
      {layout.kinds.length > 0 ? (
        <div className="flex flex-col gap-6" data-testid="news-front-kinds">
          {layout.kinds.map((k) => (
            <Block
              key={k.kind}
              title={tf(`newsfront.kinds.${k.kind}`)}
              testId={`news-front-kind-${k.kind}`}
            >
              <Timeline entries={k.items} now={now} />
            </Block>
          ))}
        </div>
      ) : null}
      <Legend />
      <Origin total={total} entries={items} />
      <p className="px-1 text-caption text-muted-foreground" data-testid="news-footer">
        {tf("newsfront.footer")}
      </p>
    </div>
  );
}

/** One section other than the front: a timeline of what it holds, with the plain empty sentence when nothing is left. */
function SectionView({
  section,
  items,
  now,
}: {
  section: Section;
  items: readonly Entry[];
  now: number;
}) {
  const mineFeed = useMineFeed();
  if (section.kind === "mine") {
    if (!mineFeed || mineFeed.items.length === 0) {
      return (
        <EmptyState
          icon={<Newspaper aria-hidden className="h-6 w-6" />}
          title={tf("newsfront.mine.empty")}
        />
      );
    }
    return (
      <div className="space-y-2" data-testid="news-section-view">
        {mineFeed.suggested ? (
          <p className="px-1 text-[0.8125rem] text-muted-foreground">
            {tf("newsfront.mine.suggested")}
          </p>
        ) : null}
        <div className="card-surface rounded-card p-4">
          <ul className="-my-1 divide-y divide-border">
            {mineFeed.items.map((e) => (
              <TeamRow key={`${e.match.fixture_id}-${e.item.id}`} entry={e} now={now} />
            ))}
          </ul>
        </div>
      </div>
    );
  }
  const shown = (
    section.kind === "competition"
      ? items.filter((e) => competitionOf(e.match) === section.name)
      : items
  )
    .slice()
    .sort((a, b) => stamp(b) - stamp(a));
  if (shown.length === 0) {
    return (
      <EmptyState
        icon={<Newspaper aria-hidden className="h-6 w-6" />}
        title={tf("newsfront.empty")}
      />
    );
  }
  return (
    <div className="card-surface rounded-card p-4" data-testid="news-section-view">
      <Timeline entries={shown} now={now} />
    </div>
  );
}

export function NewsFeedPage() {
  const open = useAuth().user?.news_feed === true;
  const [mine, setMine] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [find, setFind] = useState<Find>(EMPTY_FIND);
  const [section, setSection] = useState<Section>({ kind: "front" });
  const q = useInfiniteQuery({
    queryKey: ["v1", "news-feed", mine, "all"],
    queryFn: ({ pageParam }) => v1.newsFeed({ mine, status: null, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last) => last.data?.next_offset ?? undefined,
    enabled: open,
    refetchInterval: 5 * 60_000,
  });
  const feed = q.data?.pages[0]?.data ?? null;
  const items = (q.data?.pages ?? []).flatMap((p) => p.data?.items ?? []);
  const now = Date.now();
  const finding = isFinding(find, mine);
  const hits = findEntries(items, find, now);
  const facets = facetsOf(items, find, now);
  const filters = activeCount(find, mine);
  const chips = [
    { key: "front", label: tf("newsfront.sections.front") },
    { key: "breaking", label: tf("newsfront.sections.breaking") },
    { key: "mine", label: tf("newsfront.sections.mine") },
    ...topCompetitions(items, 2).map((name) => ({ key: `competition:${name}`, label: name })),
  ];
  const current = chips.some((c) => c.key === sectionKey(section))
    ? section
    : { kind: "front" as const };
  const wider = find.range !== "all" ? widerRange(items, find, now) : null;
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4" data-testid="news-feed">
      <FrontHeader today={formatDateLong(now)} updatedAt={q.dataUpdatedAt} now={now} />
      <PageTitle
        quiet
        title={finding ? tf("newsfront.find.title") : t("match.newsFeed.title")}
        subtitle={t("match.newsFeed.subtitle")}
      />
      {!open ? (
        <EmptyState
          icon={<Newspaper aria-hidden className="h-6 w-6" />}
          title={t("match.newsFeed.closed")}
        />
      ) : (
        <>
          <SearchBox value={find.query} onChange={(query) => setFind({ ...find, query })} />
          {find.query.trim() ? (
            <p className="px-1 text-caption text-muted-foreground">{tf("newsfront.find.hint")}</p>
          ) : null}
          {withFront(find, mine) ? (
            <SectionChips
              label={tf("newsfront.sections.label")}
              options={chips}
              value={sectionKey(current)}
              onChange={(key) =>
                setSection(
                  key.startsWith("competition:")
                    ? { kind: "competition", name: key.slice("competition:".length) }
                    : ({ kind: key } as Section),
                )
              }
            />
          ) : null}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setFiltersOpen((v) => !v)}
              aria-expanded={filtersOpen}
              aria-controls="news-filters"
              data-testid="news-filters-toggle"
              className="tap-y relative inline-flex w-fit items-center gap-1.5 rounded-full border border-border px-3.5 py-1.5 text-[0.8125rem] font-semibold text-foreground-soft hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <ListFilter aria-hidden className="h-4 w-4" />
              {filters > 0
                ? tf("newsfront.filters.buttonActive", { count: filters })
                : tf("newsfront.filters.button")}
            </button>
            <SortToggle value={find.sort} onChange={(sort) => setFind({ ...find, sort })} />
          </div>
          {filtersOpen ? (
            <FilterSheet
              find={find}
              facets={facets}
              mine={mine}
              shown={hits.length}
              onChange={setFind}
              onMine={setMine}
              onClose={() => setFiltersOpen(false)}
            />
          ) : null}
          <AppliedChips find={find} mine={mine} onChange={setFind} onMine={setMine} />
          {mine && feed?.suggested ? (
            <p className="px-1 text-[0.8125rem] text-muted-foreground">
              {t("match.newsFeed.mineSuggested")}
            </p>
          ) : null}
          {q.isPending ? (
            <SkeletonCards count={3} />
          ) : q.isError ? (
            <ErrorState error={q.error} onRetry={() => void q.refetch()} />
          ) : items.length === 0 ? (
            <EmptyState
              icon={<Newspaper aria-hidden className="h-6 w-6" />}
              title={t(mine ? "match.newsFeed.emptyFilter" : "match.newsFeed.empty")}
              body={t("match.newsFeed.emptyBody")}
            />
          ) : finding ? (
            hits.length === 0 ? (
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
            ) : (
              <>
                <ResultsLine entries={hits} />
                <ul className="space-y-4" data-testid="news-feed-list">
                  {hits.map((entry) => (
                    <FeedItem key={`${entry.match.fixture_id}-${entry.item.id}`} entry={entry} />
                  ))}
                </ul>
                {wider && find.range !== "all" ? (
                  <ExpandRange
                    range={find.range}
                    to={wider.to}
                    count={wider.count}
                    onExpand={() => setFind({ ...find, range: wider.to })}
                  />
                ) : null}
              </>
            )
          ) : (
            <>
              <p className="numeric px-1 text-[0.8125rem] text-muted-foreground" aria-live="polite">
                {t("match.newsFeed.count", { count: feed?.total ?? items.length })}
              </p>
              {current.kind === "front" ? (
                <NewsFront
                  items={items}
                  total={feed?.total ?? items.length}
                  go={setSection}
                  now={now}
                />
              ) : (
                <SectionView section={current} items={items} now={now} />
              )}
              {q.hasNextPage ? (
                <button
                  type="button"
                  onClick={() => void q.fetchNextPage()}
                  disabled={q.isFetchingNextPage}
                  data-testid="news-feed-more"
                  className={buttonVariants({ variant: "secondary", block: true })}
                >
                  {t("match.newsFeed.more")}
                </button>
              ) : null}
            </>
          )}
        </>
      )}
    </div>
  );
}
