/**
 * «Más picks con valor» (UX-510; lámina K01, «Todas las selecciones»): what else pays more than it is worth, apart from the day's picks -
 * those are over it, on their own cards, and are not said again. It opens on the next 24 hours; when there is nothing there, it looks
 * at the next seven days on its own and says so; and when there is nothing at all, it is not on the page. A reader only ever sees what
 * PrediGol recommends (UX-002): what it does not recommend now is counted, never shown.
 */
import { useMemo, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ListFilter, RotateCcw } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import type { PickCard, PicksBoard } from "@/lib/api/v1/types_product";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import { isDelayed } from "@/lib/freshness";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { formatRelative } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { cn } from "@/lib/utils";
import {
  defaultScope,
  followSet,
  reasonOf,
  whyOf,
  type FollowSet,
  type Scope,
} from "@/product/favorites/follow";
import { ScopeSwitch } from "@/product/favorites/ScopeSwitch";
import { WhyChip } from "@/product/favorites/WhyChip";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { ShadowBadge } from "@/product/shared/Bits";
import { DataDelayed } from "@/product/shared/DataDelayed";
import { FilterSheet } from "@/product/shared/FilterSheet";
import { MARKETS, emptyReason, marketShort } from "@/product/shared/markets";
import { Pager } from "@/product/shared/Pager";
import { usePaged } from "@/product/shared/paging";
import {
  Card,
  EmptyState,
  ErrorState,
  SectionHeader,
  SkeletonBlock,
} from "@/product/shared/States";
import { ChipGroup } from "./Controls";
import { CompetitionSelect, Field } from "./Field";
import {
  DEFAULT_FILTERS,
  ODDS_RANGES,
  ODDS_RANGE_KEYS,
  WINDOWS,
  activeCount,
  isDefault,
  toQuery,
  type OddsRange,
  type PickFilters,
} from "./filters";
import { keyOfPick } from "./samePick";
import { SelectionsTable } from "./SelectionsTable";

const WIDEST = WINDOWS[WINDOWS.length - 1] ?? DEFAULT_FILTERS.hours;
const WIDE_FILTERS: PickFilters = { ...DEFAULT_FILTERS, hours: WIDEST };

/** With fewer than these on the page there is nothing to filter: the whole list is in view. */
export const FILTERS_FROM = 6;

export interface MorePicksState {
  /** What goes here is not known yet. */
  pending: boolean;
  /** «solo fútbol», another day: nothing is asked and nothing is shown. */
  enabled: boolean;
  error: unknown;
  retry: () => void;
  board: PicksBoard | null;
  asOf: string | null;
  refreshing: boolean;
  /** The board's picks without the day's. */
  picks: readonly PickCard[];
  /** Nothing in the next 24 hours: these are of the next seven days. */
  wide: boolean;
  filters: PickFilters;
  setFilters: (next: PickFilters) => void;
  /** The leagues and teams the reader chose; null for the owner, or while they chose none. */
  follow: FollowSet | null;
}

export function useMorePicks({
  enabled,
  waiting,
  ofDay,
}: {
  enabled: boolean;
  /** The day's set is still coming: until then it is not known what is not here. */
  waiting: boolean;
  ofDay: ReadonlySet<string>;
}): MorePicksState {
  const auth = useAuth();
  const preview = usePreviewParam();
  const [filters, setFilters] = useState<PickFilters>(DEFAULT_FILTERS);
  // Plan UX, B2: the reader's own first, every other one a tap away. The suggested leagues of who chose none are nobody's (UX-510).
  const reader = auth.user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader && enabled });
  const undecided = useHold(reader && enabled && favorites.isPending);
  const follow = useMemo(() => {
    const set = reader ? followSet(favorites.data) : null;
    return set && !set.suggested ? set : null;
  }, [reader, favorites.data]);

  const rest = (board: PicksBoard | undefined) =>
    (board?.picks ?? []).filter((p) => !ofDay.has(keyOfPick(p)));
  const near = useQuery({
    ...live.productPicks(toQuery(filters), preview),
    placeholderData: keepPreviousData,
    enabled,
  });
  const nearBoard = near.data?.data;
  const lookFurther =
    enabled &&
    !waiting &&
    isDefault(filters) &&
    !!nearBoard &&
    !near.isPlaceholderData &&
    rest(nearBoard).length === 0;
  const far = useQuery({
    ...live.productPicks(toQuery(WIDE_FILTERS), preview),
    enabled: lookFurther,
  });
  const wide = lookFurther && rest(far.data?.data).length > 0;
  const shown = wide ? far : near;
  return {
    pending: enabled && (waiting || undecided || near.isPending || (lookFurther && far.isPending)),
    enabled,
    error: near.isError ? near.error : null,
    retry: () => void near.refetch(),
    board: shown.data?.data ?? null,
    asOf: shown.data?.meta.data_as_of ?? null,
    refreshing: near.isPlaceholderData,
    picks: rest(shown.data?.data),
    wide,
    filters,
    setFilters,
    follow,
  };
}

export function MorePicks({
  pending,
  enabled,
  error,
  retry,
  board,
  asOf,
  refreshing,
  picks,
  wide,
  filters,
  setFilters,
  follow,
}: MorePicksState) {
  const admin = useAuth().showAdmin;
  const [scope, setScope] = useState<Scope | null>(null);
  const filtered = !isDefault(filters);
  const own = follow ? picks.filter((p) => reasonOf(p, follow) !== null) : [];
  // it opens on the reader's own when there are some: never on an empty list with the others behind a tap (UX-510)
  const split = own.length > 0 && own.length < picks.length;
  const chosen = defaultScope(follow, scope, own.length);
  const mineOnly = follow !== null && chosen === "mine";
  const shown = mineOnly ? own : picks;
  const paged = usePaged(shown, `${JSON.stringify(toQuery(filters))}|${chosen}`);
  if (!enabled) return null;
  if (pending)
    return (
      <Loading className="space-y-3" data-testid="picks-all-loading">
        <SkeletonBlock className="h-5 w-48" />
        <SkeletonBlock className="h-40" />
      </Loading>
    );
  const shadow = board?.source === "shadow_preview";
  // nothing in the next 24 hours nor in the next seven days, and no filter chosen: the block has nothing to say
  if (!error && !filtered && picks.length === 0) return null;
  const withheld = board?.withheld ?? 0;
  // the picks of the matches' readings (UX-581) are there for their reasons, not for what they pay over their worth
  const reading = picks.length > 0 && picks.every((p) => isIdeaPick(p.pick_id));

  return (
    <section className="scroll-mt-20 space-y-3" id="picks-all" data-testid="picks-all">
      <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-2">
        <SectionHeader
          className="min-w-0 flex-1 basis-60"
          title={t(reading ? "picks.all.readingTitle" : "picks.all.title")}
          subtitle={
            error ? undefined : t(reading ? "picks.all.readingSubtitle" : "picks.all.subtitle")
          }
          icon={<ListFilter aria-hidden className="h-4 w-4 text-primary" />}
        />
        <div className="flex flex-wrap items-center gap-2">
          {shadow ? <ShadowBadge /> : null}
          {filtered ? (
            <button
              type="button"
              onClick={() => setFilters(DEFAULT_FILTERS)}
              data-testid="filters-reset"
              className="tap-y relative inline-flex h-9 items-center gap-1.5 rounded-full border border-border-strong px-3 text-[0.8125rem] font-medium text-foreground transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <RotateCcw aria-hidden className="h-3.5 w-3.5" />
              {t("picks.filters.reset")}
            </button>
          ) : null}
          {!error && (filtered || picks.length >= FILTERS_FROM) ? (
            <FilterSheet
              testId="picks-filters-sheet"
              guide="picks-filters"
              everywhere
              active={activeCount(filters)}
              onReset={() => setFilters(DEFAULT_FILTERS)}
              showLabel={t("picks.filters.show", { count: shown.length })}
            >
              <FilterFields filters={filters} onChange={setFilters} board={board} />
            </FilterSheet>
          ) : null}
        </div>
      </div>
      {error ? (
        <Card>
          <ErrorState error={error} onRetry={retry} />
        </Card>
      ) : shown.length === 0 ? (
        <Card>
          <div data-testid={picks.length > 0 ? "picks-mine-empty" : "picks-none"}>
            <EmptyState
              compact
              icon={<ListFilter aria-hidden className="h-5 w-5" />}
              title={
                picks.length > 0
                  ? t("picks.mine.empty")
                  : emptyReason(board?.reason ?? "no_picks_match_filters")
              }
              body={
                // never «no picks» while there are some: the others are counted and one tap away
                picks.length > 0 ? t("picks.mine.others", { count: picks.length }) : undefined
              }
              action={
                picks.length > 0 ? (
                  <button
                    type="button"
                    onClick={() => setScope("all")}
                    data-testid="picks-mine-see-all"
                    className="tap-y relative inline-flex h-9 items-center rounded-full border border-border-strong px-4 text-xs font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {t("picks.mine.seeAll", { count: picks.length })}
                  </button>
                ) : undefined
              }
            />
          </div>
        </Card>
      ) : (
        <>
          {wide ? (
            <p className="text-sm text-muted-foreground" data-testid="picks-wide">
              {t("picks.all.wide")}
            </p>
          ) : null}
          {split ? (
            <ScopeSwitch
              value={chosen}
              onChange={setScope}
              mine={own.length}
              all={picks.length}
              testId="picks-scope"
            />
          ) : null}
          <p className="sr-only" aria-live="polite" data-testid="picks-count">
            {t("picks.count", { count: shown.length })}
          </p>
          {/* lámina K01: one compact table; each row opens in place to its whole card */}
          <div
            aria-busy={refreshing}
            data-testid="picks-list"
            className={cn("transition-opacity", refreshing && "opacity-60")}
          >
            <SelectionsTable
              picks={paged.items}
              shadow={shadow}
              why={
                follow
                  ? (pick) => {
                      const why = whyOf(reasonOf(pick, follow), false);
                      return why ? (
                        <WhyChip why={why} testId="pick-why" className="text-micro" />
                      ) : null;
                    }
                  : undefined
              }
            />
          </div>
          {withheld > 0 ? (
            <p className="text-caption text-muted-foreground" data-testid="picks-withheld">
              {t("picks.withheld", { count: withheld })}
            </p>
          ) : null}
          {asOf && admin ? (
            <p className="text-caption text-muted-foreground">
              {t("picks.pricesUpdated", { when: formatRelative(asOf) })}
            </p>
          ) : asOf && isDelayed("day", asOf) ? (
            <DataDelayed />
          ) : null}
          <Pager
            paged={paged}
            className="pt-1"
            onChange={() =>
              document.getElementById("picks-all")?.scrollIntoView({ behavior: "smooth" })
            }
          />
        </>
      )}
    </section>
  );
}

function oddsLabel(key: OddsRange): string {
  const range = ODDS_RANGES[key];
  if (range.min === undefined) return t("picks.filters.oddsAll");
  if (range.max === undefined) return t("picks.filters.oddsFrom", { min: formatOdds(range.min) });
  return t("picks.filters.oddsRange", { min: formatOdds(range.min), max: formatOdds(range.max) });
}

function windowLabel(hours: number): string {
  return hours > 72
    ? t("picks.filters.days", { count: Math.round(hours / 24) })
    : t("picks.filters.hours", { count: hours });
}

function FilterFields({
  filters,
  onChange,
  board,
}: {
  filters: PickFilters;
  onChange: (next: PickFilters) => void;
  board: PicksBoard | null;
}) {
  const set = (patch: Partial<PickFilters>) => onChange({ ...filters, ...patch });
  return (
    <>
      <CompetitionSelect
        value={filters.competition}
        competitions={board?.competitions ?? []}
        onChange={(competition) => set({ competition })}
        testId="filter-competition"
      />
      <Field label={t("picks.filters.window")}>
        <ChipGroup
          label={t("picks.filters.window")}
          value={filters.hours}
          options={WINDOWS.map((h) => ({ value: h, label: windowLabel(h) }))}
          onChange={(hours) => set({ hours })}
          testId="filter-window"
        />
      </Field>
      <Field label={t("picks.filters.market")}>
        <ChipGroup
          label={t("picks.filters.market")}
          value={filters.market ?? "all"}
          options={[
            { value: "all", label: t("common.all") },
            ...MARKETS.map((m) => ({ value: m as string, label: marketShort(m) })),
          ]}
          onChange={(m) => set({ market: m === "all" ? null : m })}
          testId="filter-market"
        />
      </Field>
      <Field label={t("picks.filters.odds")}>
        <ChipGroup
          label={t("picks.filters.odds")}
          value={filters.odds}
          options={ODDS_RANGE_KEYS.map((k) => ({
            value: k,
            label: <span className="numeric">{oddsLabel(k)}</span>,
          }))}
          onChange={(odds) => set({ odds })}
          testId="filter-odds"
        />
      </Field>
    </>
  );
}
