/**
 * Noticias as a section (plan maestro UX/UI 2026, decision 2; sheets N01 to N03): the news the matches already show, of
 * the matches not yet over, newest first - each with its match, its sources and how certain it is. The filters are the
 * status (confirmed, probable, contradictory, rumour) and «Solo lo que sigo». Read only: GET /news, behind FBI_NEWS_FEED.
 * Without items it says so: nothing is filled in.
 */
import { useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, ListFilter, Newspaper } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { v1 } from "@/lib/api/v1/client";
import type { FeedStatus, TodayNewsItem } from "@/lib/api/v1/types_news";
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
  Origin,
  SearchBox,
  SectionChips,
  SeeAll,
  TeamRow,
  Timeline,
} from "./FrontParts";
import {
  type Entry,
  type Section,
  layoutOf,
  matchesQuery,
  sectionKey,
  stamp,
  topCompetitions,
} from "./front";
import { t as tf } from "./frontText";
import { t as ti } from "./itemText";
import { kindLabel } from "./news";

const FILTERS: readonly (FeedStatus | "all")[] = [
  "all",
  "CONFIRMED",
  "PROBABLE",
  "CONTRADICTORY",
  "RUMOR",
];
/** The unified plan (FBI_NEWS_V2; decision D-04): no «Rumores» tab - each news item says its own confirmation level. */
const FILTERS_V2: readonly (FeedStatus | "all")[] = [
  "all",
  "CONFIRMED",
  "PROBABLE",
  "CONTRADICTORY",
];

export { frontOf } from "./front";

/**
 * The editorial front (maqueta 08) is a way of laying out the feed the reader already has (GET /news, behind
 * FBI_NEWS_FEED): it uses no News v2 data, image or source, so it does not wait for FBI_NEWS_V2. It shows on the
 * unfiltered feed; a filter or «Solo lo que sigo» keeps the plain list.
 */
export function withFront(status: FeedStatus | "all", mine: boolean): boolean {
  return status === "all" && !mine;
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
        <span className="min-w-0 truncate">
          <span className="font-semibold text-foreground">
            {match.home} – {match.away}
          </span>
          {" · "}
          {match.competition} · {formatKickoff(match.kickoff_at)}
        </span>
        <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0" />
      </Link>
      <NewsCard item={item} />
      <Link
        to="/news/item/$fixtureId/$itemId"
        params={{ fixtureId: String(match.fixture_id), itemId: item.id }}
        data-testid="news-feed-open"
        className="tap-y relative mt-1 inline-flex items-center gap-1 px-1 text-caption font-semibold text-primary hover:underline"
      >
        {ti("newsitem.actions.open")}
        <ChevronRight aria-hidden className="h-3 w-3" />
      </Link>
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
      ? items.filter((e) => e.match.competition === section.name)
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
  const v2 = useAuth().user?.news_v2 === true;
  const [status, setStatus] = useState<FeedStatus | "all">("all");
  const [mine, setMine] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [section, setSection] = useState<Section>({ kind: "front" });
  const q = useInfiniteQuery({
    queryKey: ["v1", "news-feed", mine, status],
    queryFn: ({ pageParam }) =>
      v1.newsFeed({ mine, status: status === "all" ? null : status, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last) => last.data?.next_offset ?? undefined,
    enabled: open,
    refetchInterval: 5 * 60_000,
  });
  const feed = q.data?.pages[0]?.data ?? null;
  const items = (q.data?.pages ?? []).flatMap((p) => p.data?.items ?? []);
  const counts = feed?.counts;
  const all = counts ? Object.values(counts).reduce((a, b) => a + b, 0) : null;
  const now = Date.now();
  const searching = query.trim() !== "";
  const hits = searching ? items.filter((e) => matchesQuery(e, query)) : items;
  const chips = [
    { key: "front", label: tf("newsfront.sections.front") },
    { key: "breaking", label: tf("newsfront.sections.breaking") },
    { key: "mine", label: tf("newsfront.sections.mine") },
    ...topCompetitions(items, 2).map((name) => ({ key: `competition:${name}`, label: name })),
  ];
  const current = chips.some((c) => c.key === sectionKey(section))
    ? section
    : { kind: "front" as const };
  const activeFilters = (status !== "all" ? 1 : 0) + (mine ? 1 : 0);
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4" data-testid="news-feed">
      <FrontHeader today={formatDateLong(now)} updatedAt={q.dataUpdatedAt} now={now} />
      <PageTitle title={t("match.newsFeed.title")} subtitle={t("match.newsFeed.subtitle")} />
      {!open ? (
        <EmptyState
          icon={<Newspaper aria-hidden className="h-6 w-6" />}
          title={t("match.newsFeed.closed")}
        />
      ) : (
        <>
          <SearchBox value={query} onChange={setQuery} />
          {withFront(status, mine) && !searching ? (
            <SectionChips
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
          <div className="flex flex-col gap-3">
            <button
              type="button"
              onClick={() => setFiltersOpen((v) => !v)}
              aria-expanded={filtersOpen}
              aria-controls="news-filters"
              data-testid="news-filters-toggle"
              className="tap-y relative inline-flex w-fit items-center gap-1.5 rounded-full border border-border px-3.5 py-1.5 text-[0.8125rem] font-semibold text-foreground-soft hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <ListFilter aria-hidden className="h-4 w-4" />
              {activeFilters > 0
                ? tf("newsfront.filters.buttonActive", { count: activeFilters })
                : tf("newsfront.filters.button")}
            </button>
            <div
              id="news-filters"
              hidden={!filtersOpen}
              className="flex flex-col gap-2"
              data-testid="news-filters"
            >
              <div
                role="radiogroup"
                aria-label={t("match.newsFeed.filterLabel")}
                className="scroll-strip -mx-1 flex gap-2 px-1 py-1"
                data-testid="news-feed-filters"
              >
                {(v2 ? FILTERS_V2 : FILTERS).map((f) => (
                  <button
                    key={f}
                    type="button"
                    role="radio"
                    aria-checked={status === f}
                    onClick={() => setStatus(f)}
                    data-testid={`news-feed-filter-${f}`}
                    className={cn(
                      "tap-y relative inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
                      status === f
                        ? "border-primary/40 bg-primary-soft text-primary"
                        : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
                    )}
                  >
                    {t(`match.newsFeed.filter.${f}`)}
                    {counts ? (
                      <span className="numeric text-xs opacity-80">
                        {f === "all" ? all : counts[f]}
                      </span>
                    ) : null}
                  </button>
                ))}
              </div>
              <label className="flex min-h-11 items-center justify-between gap-4 px-1">
                <span className="text-sm font-medium">{t("match.newsFeed.mine")}</span>
                <Switch checked={mine} onCheckedChange={setMine} data-testid="news-feed-mine" />
              </label>
            </div>
          </div>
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
              title={t(
                status === "all" && !mine ? "match.newsFeed.empty" : "match.newsFeed.emptyFilter",
              )}
              body={t("match.newsFeed.emptyBody")}
            />
          ) : searching ? (
            hits.length === 0 ? (
              <EmptyState
                icon={<Newspaper aria-hidden className="h-6 w-6" />}
                title={tf("newsfront.search.none", { q: query.trim() })}
                body={tf("newsfront.search.noneBody")}
              />
            ) : (
              <>
                <p
                  className="numeric px-1 text-[0.8125rem] text-muted-foreground"
                  aria-live="polite"
                >
                  {tf("newsfront.search.results", { count: hits.length, q: query.trim() })}
                </p>
                <ul className="space-y-4" data-testid="news-feed-list">
                  {hits.map((entry) => (
                    <FeedItem key={`${entry.match.fixture_id}-${entry.item.id}`} entry={entry} />
                  ))}
                </ul>
              </>
            )
          ) : (
            <>
              <p className="numeric px-1 text-[0.8125rem] text-muted-foreground" aria-live="polite">
                {t("match.newsFeed.count", { count: feed?.total ?? items.length })}
              </p>
              {withFront(status, mine) ? (
                current.kind === "front" ? (
                  <NewsFront
                    items={items}
                    total={feed?.total ?? items.length}
                    go={setSection}
                    now={now}
                  />
                ) : (
                  <SectionView section={current} items={items} now={now} />
                )
              ) : (
                <ul className="space-y-4" data-testid="news-feed-list">
                  {items.map((entry) => (
                    <FeedItem key={`${entry.match.fixture_id}-${entry.item.id}`} entry={entry} />
                  ))}
                </ul>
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
