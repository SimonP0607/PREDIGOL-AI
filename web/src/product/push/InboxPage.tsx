/**
 * «Avisos» (plan maestro UX/UI 2026, decision 1; sheet I05; UX-517; UX-594, the owner's board, 5): what PrediGol told this reader in the last
 * 30 days, whether a device received it or not. Of a match, everything together: how it stands, and under it each thing with its minute
 * or its hour. How what they saved ended wears its mark, as in Mis picks; a notice opens its page. Opening «Avisos» is having seen
 * them: the bell goes to zero and the new ones keep their dot while the page is open, or until they say so. Where this device does not
 * receive them yet, it says so first. GET /me/inbox, behind FBI_INBOX.
 */
import { useEffect, useState } from "react";
import { useInfiniteQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  Bell,
  CalendarClock,
  ChevronRight,
  Dices,
  Flag,
  Goal,
  ListChecks,
  Medal,
  Newspaper,
  Pause,
  Play,
  RectangleVertical,
  Settings2,
  Shirt,
  ShieldCheck,
  Target,
  Trophy,
  UserRound,
} from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { v1 } from "@/lib/api/v1/client";
import type {
  Inbox,
  InboxCategory,
  InboxFilter,
  InboxItem,
  InboxMatch,
  InboxUnread,
} from "@/lib/api/v1/types_inbox";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatKickoffInside, formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { RESULT_MARK } from "@/product/records/mine/marks";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { INBOX_UNREAD_KEY, noticeTarget } from "./inbox";
import { InboxDevice } from "./InboxDevice";
import { cardsOf, FILTERS_FROM, groupByDay, noticeWhen } from "./inboxDays";

const FILTERS: readonly InboxFilter[] = ["all", "matches", "picks", "account"];
const LIST_KEY = ["me", "inbox", "list"] as const;

const allRead = (list: InfiniteData<Inbox>): InfiniteData<Inbox> => ({
  ...list,
  pages: list.pages.map((page) => ({
    ...page,
    unread: 0,
    items: page.items.map((item) => (item.read ? item : { ...item, read: true })),
  })),
});

const ICON: Record<InboxCategory, typeof Bell> = {
  lineup: Shirt,
  change: CalendarClock,
  start: Play,
  goals: Goal,
  saved_goals: Goal,
  reds: RectangleVertical,
  half: Pause,
  end: Flag,
  story: Newspaper,
  result: Trophy,
  picks: Target,
  pools: Medal,
  challenge: Dices,
  digest: ListChecks,
  account: UserRound,
  security: ShieldCheck,
  reminder: Bell,
};

function NewDot() {
  return (
    <span className="h-2 w-2 shrink-0 rounded-full bg-primary">
      <span className="sr-only">{t("push.inbox.newMark")}</span>
    </span>
  );
}

const PLAYED: ReadonlySet<string> = new Set(["live", "finished"]);

/** How the match stands: over, being played, or when it is; put off or called off, in the page's own words. */
function stands(m: InboxMatch): string {
  if (m.status_group === "finished") return t("push.inbox.over");
  if (m.status_group === "live") return t("push.inbox.live");
  if (m.status_group === "scheduled") return formatKickoffInside(m.kickoff_at);
  return t(`common.status.${m.status_group}`);
}

/** Everything that was told of a match: how it stands and, under it, each thing with its minute - or its hour, before it began. */
export function MatchNotices({
  match,
  items,
  isNew,
}: {
  match: InboxMatch;
  items: readonly InboxItem[];
  isNew: boolean;
}) {
  const { home, away } = match;
  const played =
    PLAYED.has(match.status_group) && match.goals_home !== null && match.goals_away !== null;
  return (
    <Card
      as="div"
      className="overflow-hidden p-0"
      data-testid="inbox-match"
      data-match={match.fixture_id}
      data-new={isNew}
    >
      <div className="flex items-center gap-3 px-4 pb-1.5 pt-3">
        <span aria-hidden className="flex shrink-0 -space-x-1.5">
          <TeamLogo src={home.logo_url} name={home.name} size={22} />
          <TeamLogo src={away.logo_url} name={away.name} size={22} />
        </span>
        <h3 className="min-w-0 flex-1 break-words text-sm font-semibold leading-snug">
          {played
            ? `${home.name} ${match.goals_home}\u2013${match.goals_away} ${away.name}`
            : `${home.name} \u2013 ${away.name}`}
        </h3>
        <span
          className={cn(
            "shrink-0 text-xs",
            match.status_group === "live" ? "font-medium text-positive" : "text-subtle-foreground",
          )}
        >
          {stands(match)}
        </span>
        {isNew ? <NewDot /> : null}
      </div>
      <ul className="px-4 pb-1.5">
        {items.map((item) => (
          <li
            key={item.id}
            className="flex gap-3 py-1 text-[0.8125rem] leading-snug"
            data-testid="inbox-line"
            data-category={item.category}
          >
            <span className="numeric w-[4.25rem] shrink-0 text-subtle-foreground">
              {item.moment ?? formatTime(item.at)}
            </span>
            <span className="min-w-0 flex-1 break-words text-foreground-soft">{item.line}</span>
          </li>
        ))}
      </ul>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.fixture_id) }}
        data-testid="inbox-match-open"
        className="flex min-h-11 items-center gap-1 border-t border-border px-4 text-sm font-medium text-primary transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        {t("push.inbox.seeMatch")}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </Card>
  );
}

export function Notice({ item, isNew }: { item: InboxItem; isNew: boolean }) {
  const mark = item.outcome ? RESULT_MARK[item.outcome] : undefined;
  const Icon = mark?.icon ?? ICON[item.category];
  const target = noticeTarget(item.url);
  return (
    <li
      data-testid="inbox-item"
      data-new={isNew}
      data-category={item.category}
      data-outcome={item.outcome ?? undefined}
    >
      <Link
        to={target.path as never}
        {...(target.hash ? { hash: target.hash } : {})}
        className="flex items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span
          aria-hidden
          className={cn(
            "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full",
            mark?.tone ?? "bg-elevated text-foreground-soft",
          )}
        >
          <Icon className="h-4 w-4" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-start justify-between gap-3">
            <span className="min-w-0 break-words text-sm font-semibold leading-snug">
              {item.title}
            </span>
            <span className="mt-px flex shrink-0 items-center gap-1.5">
              <span className="numeric text-xs text-subtle-foreground">{noticeWhen(item.at)}</span>
              {isNew ? <NewDot /> : null}
            </span>
          </span>
          <span className="mt-0.5 block break-words text-[0.8125rem] leading-snug text-muted-foreground">
            {item.body}
          </span>
        </span>
      </Link>
    </li>
  );
}

export function InboxPage() {
  const open = useAuth().user?.inbox === true;
  // «solo fútbol» or a pause (PM-14-07): the API leaves out the notices about picks, and this their chip
  const noPrices = useNoPrices();
  const qc = useQueryClient();
  const [filter, setFilter] = useState<InboxFilter>("all");
  const q = useInfiniteQuery({
    queryKey: [...LIST_KEY, filter],
    queryFn: ({ pageParam }) => v1.inbox(filter, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last) => last.next_offset ?? undefined,
    enabled: open,
    staleTime: 30_000,
  });
  const items = (q.data?.pages ?? []).flatMap((p) => p.items);
  const matches = (q.data?.pages ?? []).flatMap((p) => p.matches);
  const first = q.data?.pages[0];
  const unread = first?.unread ?? 0;
  // the ones that were new when they were first seen here: they keep their dot while the page is open
  const [fresh, setFresh] = useState<ReadonlySet<number>>(() => new Set());
  const arrived = items.filter((i) => !i.read && !fresh.has(i.id)).map((i) => i.id);
  if (arrived.length > 0) setFresh(new Set([...fresh, ...arrived]));
  useEffect(() => {
    if (unread === 0) return;
    let done = false;
    const mark = () => {
      // a page opened in a tab nobody is looking at has shown nothing yet
      if (done || document.visibilityState !== "visible") return;
      done = true;
      v1.markInboxRead()
        .then((left) => qc.setQueryData(INBOX_UNREAD_KEY, left))
        .catch(() => {
          // the next visit tries again: a notice left unread is never a lost one
        });
    };
    mark();
    document.addEventListener("visibilitychange", mark);
    return () => document.removeEventListener("visibilitychange", mark);
  }, [unread, qc]);
  // on leaving, what this visit read is no longer new: coming back from a notice shows the list without its dots
  useEffect(
    () => () => {
      if (qc.getQueryData<InboxUnread>(INBOX_UNREAD_KEY)?.unread !== 0) return;
      qc.setQueriesData<InfiniteData<Inbox>>(
        { queryKey: LIST_KEY },
        (list) => list && allRead(list),
      );
    },
    [qc],
  );
  const isNew = (item: InboxItem) => fresh.has(item.id) || !item.read;
  const seen = () => {
    setFresh(new Set());
    qc.setQueriesData<InfiniteData<Inbox>>({ queryKey: LIST_KEY }, (list) => list && allRead(list));
  };
  // a handful of notices needs no filter; once there was one, it stays while the reader goes from one to another
  const [many, setMany] = useState(false);
  if (!many && filter === "all" && (first?.total ?? 0) >= FILTERS_FROM) setMany(true);

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-4" data-testid="inbox">
      <PageTitle
        title={t("push.inbox.title")}
        subtitle={t("push.inbox.subtitle")}
        right={
          open ? (
            <Link
              to="/profile"
              hash="notifications"
              data-testid="inbox-settings"
              className={buttonVariants({ variant: "secondary", size: "sm" })}
            >
              <Settings2 aria-hidden />
              {t("push.inbox.toSettings")}
            </Link>
          ) : undefined
        }
      />
      {!open ? (
        <EmptyState
          icon={<Bell aria-hidden className="h-6 w-6" />}
          title={t("push.inbox.closed")}
        />
      ) : (
        <>
          <InboxDevice />
          {many ? (
            <ChipChoice
              value={filter}
              onChange={setFilter}
              label={t("push.inbox.filterLabel")}
              testId="inbox-filter"
              options={FILTERS.filter((f) => !(noPrices && f === "picks")).map((f) => ({
                value: f,
                label: t(`push.inbox.filter.${f}`),
              }))}
            />
          ) : null}
          {q.isPending ? (
            <SkeletonCards count={3} />
          ) : q.isError ? (
            <ErrorState error={q.error} onRetry={() => void q.refetch()} />
          ) : items.length === 0 ? (
            <EmptyState
              icon={<Bell aria-hidden className="h-6 w-6" />}
              title={t(filter === "all" ? "push.inbox.empty" : "push.inbox.emptyFilter")}
              body={filter === "all" ? t("push.inbox.emptyBody") : undefined}
            />
          ) : (
            <>
              <div className="flex flex-col gap-5" data-testid="inbox-list">
                {groupByDay(cardsOf(items, matches)).map(({ day, items: cards }, at) => (
                  <section
                    key={day}
                    aria-labelledby={`inbox-day-${day}`}
                    data-testid="inbox-day"
                    data-day={day}
                    className="space-y-2"
                  >
                    <div className="flex min-h-7 items-center justify-between gap-3">
                      <h2 id={`inbox-day-${day}`} className={SECTION_TITLE}>
                        {t(`push.inbox.group.${day}`)}
                      </h2>
                      {at === 0 && items.some(isNew) ? (
                        <button
                          type="button"
                          onClick={seen}
                          data-testid="inbox-mark-all"
                          className="tap-y relative text-xs font-medium text-primary hover:underline"
                        >
                          {t("push.inbox.markAll")}
                        </button>
                      ) : null}
                    </div>
                    {cards.map((card) =>
                      card.kind === "match" ? (
                        <MatchNotices
                          key={card.key}
                          match={card.match}
                          items={card.items}
                          isNew={card.items.some(isNew)}
                        />
                      ) : (
                        <Card key={card.key} as="div" className="overflow-hidden p-0">
                          <ul className="divide-y divide-border">
                            {card.items.map((item) => (
                              <Notice key={item.id} item={item} isNew={isNew(item)} />
                            ))}
                          </ul>
                        </Card>
                      ),
                    )}
                  </section>
                ))}
              </div>
              {q.hasNextPage ? (
                <button
                  type="button"
                  onClick={() => void q.fetchNextPage()}
                  disabled={q.isFetchingNextPage}
                  data-testid="inbox-more"
                  className={buttonVariants({ variant: "secondary", block: true })}
                >
                  {t("push.inbox.more")}
                </button>
              ) : null}
            </>
          )}
        </>
      )}
    </div>
  );
}
