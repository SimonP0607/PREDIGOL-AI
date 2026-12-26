/**
 * «Terminados» (Mis picks, UX-512): the parlays of the reader that are over, by the day he saved them and one line each - the seventy lost
 * ones of a season were seventy open cards -, or his picks, by the day of their match, with a search and their filters. The two apart: a
 * reader keeps one or the other. Read a page at a time (plan UX, A1), each with how many there are.
 */
import { useEffect, useMemo, useState } from "react";
import { useRouterState } from "@tanstack/react-router";
import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Bookmark, Download } from "lucide-react";
import { exportUrl } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { UserParlay, UserPick } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { dayKey, formatDateLong, formatDateYear, relativeDay, todayKey } from "@/lib/time";
import { useDebounced } from "@/lib/useDebounced";
import { cn } from "@/lib/utils";
import { useUsefulMoment } from "@/product/feedback/moments";
import { ChipGroup } from "@/product/picks/Controls";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, EmptyState, ErrorState, LoadingBlock } from "@/product/shared/States";
import { NO_FILTER, activeCount, toApiFilter, type PicksFilterState } from "../myPicksFilter";
import { parlaysByDay } from "../parlayHistory";
import { PicksFilters, PicksSearch } from "../PicksFilters";
import { PicksSummaryBlock } from "../PicksSummary";
import { PAGES_TO_FIND, parlayAnchor, parlayOf } from "./anchor";
import { DoneParlayRow } from "./ParlayCard";
import { SavedPickRow } from "./PickRow";

const PICKS_PAGE = 25;
const PARLAYS_PAGE = 20;
/** The first pages of what is over, whatever a filter says: the page itself asks with them whether there is anything. */
export const DONE_PICKS = live.myPicksPages(PICKS_PAGE, toApiFilter(NO_FILTER), "settled");
export const DONE_PARLAYS = live.myParlaysPages(PARLAYS_PAGE, "settled");

/** «Hoy» · «Ayer» · «sábado, 4 de octubre» · «4 oct 2025» for another year. */
export function dayHeading(day: string, at: string): string {
  const rel = relativeDay(at);
  if (rel) return t(`common.day.${rel}`);
  return day.slice(0, 4) === todayKey().slice(0, 4) ? formatDateLong(at) : formatDateYear(at);
}

/**
 * The list goes by the day of the match, newest first, and is read page by page in that order (plan UX, B5: «paginación por
 * fecha»): each day under its own heading in the reader's time zone, so a long record is walked by date.
 */
export function picksByDay(picks: readonly UserPick[]): Array<[string, UserPick[]]> {
  const days: Array<[string, UserPick[]]> = [];
  for (const p of picks) {
    const day = dayKey(p.match.kickoff_at);
    const last = days[days.length - 1];
    if (last && last[0] === day) last[1].push(p);
    else days.push([day, [p]]);
  }
  return days;
}

/** The next page of a list read page by page, with how many of how many are shown; how many there are once they are all here. */
function More({
  shown,
  total,
  more,
  busy,
  onMore,
  all,
  testId,
}: {
  shown: number;
  total: number;
  more: boolean;
  busy: boolean;
  onMore: () => void;
  /** «Los 32 picks, todos a la vista.»: only of a list longer than a page. */
  all: string | null;
  testId: string;
}) {
  if (!more && total <= shown)
    return all ? (
      <p
        className="numeric text-center text-caption text-subtle-foreground"
        data-testid={`${testId}-all`}
      >
        {all}
      </p>
    ) : null;
  return (
    <div className="flex flex-wrap items-center justify-center gap-3">
      <span
        className="numeric text-caption text-subtle-foreground"
        data-testid={`${testId}-more-count`}
      >
        {t("records.mine.done.count", { shown: fmtInt(shown), total: fmtInt(total) })}
      </span>
      <button
        type="button"
        onClick={onMore}
        disabled={busy || !more}
        data-testid={`${testId}-more`}
        className="inline-flex min-h-9 items-center rounded-full border border-border-strong px-4 text-xs font-semibold hover:bg-elevated disabled:opacity-50 pointer-coarse:min-h-11"
      >
        {t("records.mine.done.more")}
      </button>
    </div>
  );
}

const DAY = "text-overline text-subtle-foreground";

export function DoneParlaysView({
  parlays,
  named = null,
}: {
  parlays: readonly UserParlay[];
  /** The parlay the page's address names: it arrives open. */
  named?: number | null;
}) {
  return (
    <>
      {parlays.some((p) => p.status === "LOST") ? (
        <p className="text-caption text-muted-foreground" data-testid="done-one-is-enough">
          {t("records.mine.done.oneIsEnough")}
        </p>
      ) : null}
      {parlaysByDay(parlays).map((g) => (
        <div key={g.day} className="space-y-2" data-testid="my-parlays-day">
          <h3 className={DAY}>{dayHeading(g.day, g.at)}</h3>
          <Card className="divide-y divide-border/70 overflow-hidden">
            {g.parlays.map((p) => (
              <DoneParlayRow key={p.id} parlay={p} named={p.id === named} />
            ))}
          </Card>
        </div>
      ))}
    </>
  );
}

export function DonePicksView({
  picks,
  busy = false,
}: {
  picks: readonly UserPick[];
  busy?: boolean;
}) {
  return (
    <div
      className={cn("space-y-4 transition-opacity", busy && "opacity-70")}
      data-testid="saved-picks-list"
    >
      {picksByDay(picks).map(([day, rows]) => (
        <div key={day} className="space-y-2" data-testid="saved-picks-day" data-day={day}>
          <h3 className={DAY}>{dayHeading(day, rows[0]!.match.kickoff_at)}</h3>
          <Card>
            <ul className="divide-y divide-border/70">
              {rows.map((p) => (
                <SavedPickRow key={p.id} pick={p} />
              ))}
            </ul>
          </Card>
        </div>
      ))}
    </div>
  );
}

function Export({ href, testId }: { href: string; testId: string }) {
  return (
    <a
      href={href}
      download
      data-testid={testId}
      className="tap-y relative inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-full border border-border-strong px-3.5 text-xs font-semibold hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <Download aria-hidden className="h-3.5 w-3.5" />
      {t("records.mine.done.export")}
    </a>
  );
}

function DonePicks({
  filter,
  onFilter,
  q,
}: {
  filter: PicksFilterState;
  onFilter: (next: PicksFilterState) => void;
  /** The search, once the reader stops typing. */
  q: string;
}) {
  const api = useMemo(() => toApiFilter({ ...filter, q }), [filter, q]);
  const pages = useInfiniteQuery({
    ...live.myPicksPages(PICKS_PAGE, api, "settled"),
    placeholderData: keepPreviousData,
  });
  const summary = useQuery({ ...live.myPicksSummary(api), placeholderData: keepPreviousData });
  const picks = pages.data?.pages.flatMap((p) => p.data) ?? [];
  const total = pages.data?.pages[0]?.meta.total ?? picks.length;
  const filtered = activeCount(filter) > 0;
  const options = summary.data?.data.options;
  return (
    <>
      <div className="flex items-center gap-2">
        <div className="min-w-0 flex-1">
          <PicksSearch value={filter.q} onChange={(value) => onFilter({ ...filter, q: value })} />
        </div>
        <PicksFilters
          value={filter}
          onChange={onFilter}
          markets={options?.markets ?? []}
          competitions={options?.competitions ?? []}
          showLabel={t("records.mine.filters.show", { count: total, n: fmtInt(total) })}
        />
      </div>
      {/* without a filter they are the ones of «Cómo vas» */}
      {filtered && summary.data && picks.length > 0 ? (
        <PicksSummaryBlock summary={summary.data.data} busy={summary.isFetching} />
      ) : null}
      {pages.isPending ? (
        <LoadingBlock className="h-40" />
      ) : pages.isError ? (
        <Card>
          <ErrorState error={pages.error} onRetry={() => void pages.refetch()} />
        </Card>
      ) : picks.length === 0 ? (
        <Card>
          <EmptyState
            compact
            icon={<Bookmark aria-hidden className="h-5 w-5" />}
            title={t(filtered ? "records.mine.filters.empty" : "records.mine.done.nonePicks")}
            action={
              filtered ? (
                <button
                  type="button"
                  onClick={() => onFilter(NO_FILTER)}
                  data-testid="mypicks-empty-reset"
                  className="tap-y relative mt-1 inline-flex h-9 items-center rounded-full border border-border-strong px-4 text-xs font-semibold hover:bg-elevated"
                >
                  {t("common.filters.reset")}
                </button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <>
          <DonePicksView picks={picks} busy={pages.isPlaceholderData} />
          <More
            shown={picks.length}
            total={total}
            more={pages.hasNextPage}
            busy={pages.isFetchingNextPage}
            onMore={() => void pages.fetchNextPage()}
            all={
              total > PICKS_PAGE
                ? t("records.mine.done.allPicks", { count: total, n: fmtInt(total) })
                : null
            }
            testId="saved-picks"
          />
        </>
      )}
    </>
  );
}

type Kind = "parlays" | "picks";

export function Finished() {
  const [filter, setFilter] = useState<PicksFilterState>(NO_FILTER);
  // the search waits for the reader to stop typing before it asks the server
  const q = useDebounced(filter.q, 300);
  const [chosen, setChosen] = useState<Kind | null>(null);
  const parlays = useInfiniteQuery(DONE_PARLAYS);
  // whether there is any pick at all that is over, whatever the filter says
  const anyPick = useInfiniteQuery(DONE_PICKS);
  const list = parlays.data?.pages.flatMap((p) => p.data) ?? [];
  const nParlays = parlays.data?.pages[0]?.meta.total ?? list.length;
  const nPicks = anyPick.data?.pages[0]?.meta.total ?? 0;
  // the one a notice opens (UX-517): read page by page until it is there, open and in sight
  const named = parlayOf(useRouterState({ select: (s) => s.location.hash }));
  const found = named !== null && list.some((p) => p.id === named);
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = parlays;
  const read = parlays.data?.pages.length ?? 0;
  useEffect(() => {
    if (named === null) return;
    if (found) document.getElementById(parlayAnchor(named))?.scrollIntoView();
    else if (hasNextPage && !isFetchingNextPage && read < PAGES_TO_FIND) void fetchNextPage();
  }, [named, found, read, hasNextPage, isFetchingNextPage, fetchNextPage]);
  // a result of one's own seen: a useful moment, after which the monthly survey may come (plan UX, B6)
  useUsefulMoment("result_seen", nParlays + nPicks > 0);
  if (parlays.isPending || anyPick.isPending) return <LoadingBlock className="h-40" />;
  const failed = parlays.isError ? parlays : anyPick.isError ? anyPick : null;
  // one that could not be read never hides the other
  const error = failed ? (
    <Card>
      <ErrorState error={failed.error} onRetry={() => void failed.refetch()} />
    </Card>
  ) : null;
  const title = (
    <h2 id="mine-done-title" className={SECTION_TITLE}>
      {t("records.mine.done.title")}
    </h2>
  );
  if (nParlays + nPicks === 0)
    return error ? (
      <section className="space-y-3" aria-labelledby="mine-done-title">
        {title}
        {error}
      </section>
    ) : null;
  const kinds: Kind[] = [
    ...(nParlays > 0 ? (["parlays"] as const) : []),
    ...(nPicks > 0 ? (["picks"] as const) : []),
  ];
  // the one with the newest result opens
  const newest = (at: string | undefined) => (at ? Date.parse(at) : 0);
  const first: Kind =
    nPicks > 0 &&
    newest(anyPick.data?.pages[0]?.data[0]?.match.kickoff_at) >
      newest(list[0]?.settled_at ?? undefined)
      ? "picks"
      : kinds[0]!;
  const kind = chosen && kinds.includes(chosen) ? chosen : found ? "parlays" : first;
  return (
    <section
      className="space-y-3"
      aria-labelledby="mine-done-title"
      data-testid={kind === "picks" ? "saved-picks" : "my-parlays"}
      data-guide="mine-parlays"
    >
      <div className="flex items-center justify-between gap-3">
        {title}
        <Export
          href={
            kind === "picks"
              ? exportUrl("picks", toApiFilter({ ...filter, q }))
              : exportUrl("parlays")
          }
          testId={kind === "picks" ? "mypicks-export" : "my-parlays-export"}
        />
      </div>
      {error}
      {kinds.length > 1 ? (
        <ChipGroup<Kind>
          label={t("records.mine.done.kind")}
          value={kind}
          onChange={setChosen}
          testId="done-kind"
          options={kinds.map((k) => ({
            value: k,
            label: `${t(`records.mine.how.${k}`)} · ${fmtInt(k === "picks" ? nPicks : nParlays)}`,
          }))}
        />
      ) : null}
      {kind === "picks" ? (
        <DonePicks filter={filter} onFilter={setFilter} q={q} />
      ) : (
        <>
          <DoneParlaysView parlays={list} named={named} />
          <More
            shown={list.length}
            total={nParlays}
            more={parlays.hasNextPage}
            busy={parlays.isFetchingNextPage}
            onMore={() => void parlays.fetchNextPage()}
            all={null}
            testId="my-parlays"
          />
        </>
      )}
    </section>
  );
}
