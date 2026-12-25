/**
 * Picks: the day's picks as PrediGol recorded them (up to five, frozen when chosen, kept
 * after kick-off with their results), then every qualified selection in the window,
 * re-priced at the best price available now - each one can be saved or added to a parlay.
 * A USER only ever sees qualified picks; when none qualifies the page says so plainly - it
 * never fills the list.
 *
 * REVIEW PREDIGOL: the day reads clearly, with its navigation (point 12); the list opens on
 * the next 24 hours and comes in pages of 15 (point 13); "Ya empezaron hoy" has its own
 * filters and pages (point 14); a price is chosen the Cuotas way (point 18).
 */
import { useId, useMemo, useState, type ReactNode } from "react";
import { keepPreviousData, useQuery, type UseQueryResult } from "@tanstack/react-query";
import { ChevronDown, Clock, History, ListFilter, RotateCcw } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import { todayKey } from "@/lib/time";
import type { Envelope } from "@/lib/api/v1/types";
import type { CompetitionBadge, PicksBoard, StartedPick } from "@/lib/api/v1/types_product";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { isDelayed } from "@/lib/freshness";
import { formatRelative, formatTime } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { cn } from "@/lib/utils";
import { ShadowBadge } from "@/product/shared/Bits";
import { DataDelayed } from "@/product/shared/DataDelayed";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { StartedMatchGroupCard } from "@/product/shared/StartedMatchGroup";
import {
  Card,
  EmptyState,
  ErrorState,
  PageTitle,
  SectionHeader,
  SkeletonBlock,
} from "@/product/shared/States";
import { competitionLabel } from "@/product/matches/country";
import { MARKETS, emptyReason, marketShort } from "@/product/shared/markets";
import { DailySetBlock } from "@/product/records/DailySetBlock";
import { DayStrip } from "@/product/records/DayNav";
import { PicksSide } from "./PicksSide";
import { SelectionsTable } from "./SelectionsTable";
import { noPickLoad } from "@/product/records/noPick";
import { Pager } from "@/product/shared/Pager";
import { usePaged } from "@/product/shared/paging";
import { groupByMatch, startedState, type StartedState } from "./started";
import { ChipGroup, ShadowToggle, type ChipOption } from "./Controls";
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
import { FilterSheet } from "@/product/shared/FilterSheet";
import { followSet, reasonOf, whyOf, type FollowSet, type Scope } from "@/product/favorites/follow";
import { ScopeSwitch } from "@/product/favorites/ScopeSwitch";
import { WhyChip } from "@/product/favorites/WhyChip";
import { useGuideScreen } from "@/product/guides/context";

const DAY_ZONE = "America/Bogota";

type BoardQuery = UseQueryResult<Envelope<PicksBoard>>;

export function PicksPage() {
  const auth = useAuth();
  const preview = usePreviewParam();
  const [filters, setFilters] = useState<PickFilters>(DEFAULT_FILTERS);
  const q = useMemo(() => toQuery(filters), [filters]);
  // The product day is Bogotá's; the previous days' sets stay one click away.
  const today = todayKey(DAY_ZONE);
  const [day, setDay] = useState(today);
  const daily = useQuery(live.daily(preview, day === today ? undefined : day));
  // Plan UX, A9: today's empty set says why (the published set's own funnel); another day's does not.
  const reason = useQuery({ ...live.noPick, enabled: day === today });
  const list = useQuery({ ...live.productPicks(q, preview), placeholderData: keepPreviousData });
  // Plan UX, B2: the selections of the reader's leagues and teams first, every one a tap away (the day's set above is
  // PrediGol's own, the same for everyone, and is never filtered or reordered).
  const reader = auth.user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader });
  const follow = useMemo(
    () => (reader ? followSet(favorites.data) : null),
    [reader, favorites.data],
  );
  // which selections the list opens on is known with the favourites (UX-488)
  const undecided = useHold(reader && favorites.isPending);
  useGuideScreen("picks", { ready: !list.isPending && !undecided && !daily.isPending });
  // Their own by default once they chose favourites; every selection while they are the suggested ones (a tap away).
  const [scope, setScope] = useState<Scope | null>(null);

  return (
    <div className="space-y-8">
      {/* Láminas K01 y K08: «Picks», what it is and when it was read; the strip of days at its right at a desk, under it on
          a phone, the chosen day always in sight. */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between lg:gap-6">
        <PageTitle
          className="min-w-0 flex-1"
          guide="picks"
          title={t("nav.picks")}
          subtitle={
            <>
              {t("picks.subtitle")}{" "}
              {daily.dataUpdatedAt ? (
                <span data-testid="picks-updated">
                  {t("picks.updatedAt", { time: formatTime(daily.dataUpdatedAt) })}{" "}
                </span>
              ) : daily.isPending ? (
                // as long as it will be, so that its line is there from the start
                <span aria-hidden className="invisible">
                  {t("picks.updatedAt", { time: formatTime(Date.now()) })}{" "}
                </span>
              ) : null}
              <GlossaryTerm term="pick">{t("picks.whatIsPick")}</GlossaryTerm>
            </>
          }
        />
        <DayStrip
          day={day}
          today={today}
          onDay={setDay}
          className="w-full min-w-0 lg:mt-1 lg:w-[36rem] lg:shrink-0"
        />
      </div>
      {/* The owner's evaluation switch on a line of its own: beside the title it squeezed the subtitle to three lines. */}
      {auth.showAdmin ? (
        <div className="-mt-4 flex justify-end">
          <ShadowToggle />
        </div>
      ) : null}
      {/* At a desk (sheet K08) the picks are the main column and the parlay of the day a side column of 380 px; the
          cards lay out by the column's room. Under 1024 px, one column as always. Each block waits for the one over it
          (`settles`): five cards or a line, nobody knows how tall the day is until it comes. */}
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_23.75rem] lg:items-start lg:gap-6">
        <div className="settles @container min-w-0 space-y-8" data-testid="picks-main">
          <DailySetBlock
            query={daily}
            nav={{ day, today }}
            noPick={day === today ? noPickLoad(reason, (n) => n) : undefined}
          />
          <AllPicks
            query={list}
            undecided={undecided}
            filters={filters}
            onChange={setFilters}
            follow={follow}
            scope={follow ? (scope ?? (follow.suggested ? "all" : "mine")) : "all"}
            onScope={setScope}
          />
          <StartedPicks />
        </div>
        <PicksSide board={daily} />
      </div>
    </div>
  );
}

const STATES: readonly StartedState[] = ["all", "live", "won", "lost", "other"];

/**
 * Today's pre-match picks whose match already kicked off: they do not disappear at kick-off.
 * Each stays as it was taken, with what the match is doing now and, at the end, its result.
 * Its own list, filters and pages (REVIEW point 14) - apart from the matches still to come.
 */
function StartedPicks() {
  const preview = usePreviewParam();
  const q = useQuery(live.startedPicks(preview));
  const all = useMemo(() => q.data?.data ?? [], [q.data]);
  const shadow = preview === "shadow";
  const [competition, setCompetition] = useState<number | null>(null);
  const [market, setMarket] = useState<string | null>(null);
  const [state, setState] = useState<StartedState>("all");
  const competitions = useMemo(() => {
    const seen = new Map<number, CompetitionBadge>();
    for (const p of all) seen.set(p.competition.id, p.competition);
    return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
  }, [all]);
  const markets = [...new Set(all.map((p) => p.market_key))];
  const shown = all.filter(
    (p: StartedPick) =>
      (competition === null || p.competition.id === competition) &&
      (market === null || p.market_key === market) &&
      (state === "all" || startedState(p) === state),
  );
  // Pages are of matches, not of cards: a match is never split between two pages (plan PICKS, F6 / L2).
  const groups = groupByMatch(shown);
  const paged = usePaged(groups, `${competition}|${market}|${state}|${all.length}`);
  if (q.isSuccess && all.length === 0) return null;
  const filtered = competition !== null || market !== null || state !== "all";
  const fields = (
    <>
      <StartedCompetition
        value={competition}
        competitions={competitions}
        onChange={setCompetition}
      />
      <Field label={t("picks.filters.market")}>
        <ChipGroup
          label={t("picks.filters.market")}
          value={market ?? "all"}
          options={[
            { value: "all", label: t("common.all") },
            ...MARKETS.filter((m) => markets.includes(m)).map((m) => ({
              value: m,
              label: marketShort(m),
            })),
          ]}
          onChange={(m) => setMarket(m === "all" ? null : m)}
          testId="started-market"
        />
      </Field>
      <Field label={t("picks.started.state")}>
        <ChipGroup
          label={t("picks.started.state")}
          value={state}
          options={STATES.map((s) => ({ value: s, label: t(`picks.started.states.${s}`) }))}
          onChange={setState}
          testId="started-state"
        />
      </Field>
    </>
  );
  return (
    <section className="space-y-3" data-testid="picks-started">
      <BlockHeader
        title={t("picks.started.title")}
        subtitle={t("picks.started.subtitle")}
        icon={<History aria-hidden className="h-4 w-4 text-gold" />}
        shadow={shadow}
      />
      {q.isPending ? (
        <CardsSkeleton count={3} tall />
      ) : q.isError ? (
        <Card>
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        </Card>
      ) : (
        <>
          {/* From 1024 px in a card; below it in the «Filtros» sheet (plan UX, A15). */}
          <div
            className="hidden gap-x-6 gap-y-4 rounded-xl border border-border bg-card p-3 sm:p-4 md:grid-cols-3 lg:grid"
            data-testid="started-filters"
          >
            {fields}
          </div>
          <div className="flex lg:hidden">
            <FilterSheet
              testId="started-filters-sheet"
              title={t("picks.started.filtersTitle")}
              active={
                (competition !== null ? 1 : 0) +
                (market !== null ? 1 : 0) +
                (state !== "all" ? 1 : 0)
              }
              onReset={() => {
                setCompetition(null);
                setMarket(null);
                setState("all");
              }}
              showLabel={t("picks.started.show", { count: shown.length })}
            >
              {fields}
            </FilterSheet>
          </div>
          <p className="text-sm font-semibold" data-testid="started-count" aria-live="polite">
            {t("picks.started.count", { count: shown.length })} ·{" "}
            {t("picks.started.matches", { count: groups.length })}
          </p>
          {shown.length === 0 ? (
            <Card>
              <EmptyState
                compact
                icon={<History aria-hidden className="h-5 w-5" />}
                title={filtered ? t("picks.started.emptyFiltered") : t("picks.started.empty")}
              />
            </Card>
          ) : (
            <div className="grid grid-cols-1 gap-3">
              {paged.items.map((g) => (
                <StartedMatchGroupCard key={g.fixtureId} group={g} shadow={shadow} />
              ))}
            </div>
          )}
          <Pager paged={paged} />
        </>
      )}
    </section>
  );
}

/** The started picks' competition: its own id in each copy (the desk's card and the phone's sheet). */
function StartedCompetition({
  value,
  competitions,
  onChange,
}: {
  value: number | null;
  competitions: CompetitionBadge[];
  onChange: (next: number | null) => void;
}) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <label htmlFor={id} className="text-label text-subtle-foreground">
        {t("picks.filters.competition")}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value === null ? "" : String(value)}
          onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
          className="h-10 w-full appearance-none truncate rounded-lg border border-border bg-background pl-3 pr-9 text-base text-foreground transition-colors hover:border-border-strong focus:border-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:text-sm pointer-coarse:h-11"
        >
          <option value="">{t("picks.filters.allCompetitions")}</option>
          {competitions.map((c) => (
            <option key={c.id} value={String(c.id)}>
              {competitionLabel(c)}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
        />
      </div>
    </div>
  );
}

function BlockHeader({
  title,
  subtitle,
  icon,
  shadow,
}: {
  title: string;
  subtitle?: string | undefined;
  icon: ReactNode;
  shadow: boolean;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2">
      <SectionHeader className="min-w-0" title={title} subtitle={subtitle} icon={icon} />
      {shadow ? <ShadowBadge className="mb-0.5" /> : null}
    </div>
  );
}

function CardsSkeleton({ count, tall = false }: { count: number; tall?: boolean }) {
  return (
    <Loading className="grid grid-cols-1 gap-3 sm:grid-cols-2 @5xl:grid-cols-3">
      {Array.from({ length: count }, (_, i) => (
        <SkeletonBlock key={i} className={tall ? "h-64" : "h-44"} />
      ))}
    </Loading>
  );
}

function AllPicks({
  query,
  undecided,
  filters,
  onChange,
  follow,
  scope,
  onScope,
}: {
  query: BoardQuery;
  /** The favourites are still asked for: which selections it opens on is not known yet. */
  undecided: boolean;
  filters: PickFilters;
  onChange: (next: PickFilters) => void;
  /** The reader's leagues and teams (plan UX, B2); null: the common list (personalisation off, or the owner). */
  follow: FollowSet | null;
  scope: Scope;
  onScope: (next: Scope) => void;
}) {
  const board = query.data?.data;
  const shadow = board?.source === "shadow_preview";
  const picks = useMemo(() => board?.picks ?? [], [board]);
  // Plan UX, B3 and UX-002 («solo verde»): what is not recommended now - no value at the best price, or downgraded or
  // rejected by the applied review - is counted, never shown.
  const withheld = board?.withheld ?? 0;
  const withheldNote =
    withheld > 0 ? (
      <p className="text-caption text-muted-foreground" data-testid="picks-withheld">
        {t("picks.withheld", { count: withheld })}
      </p>
    ) : null;
  const own = useMemo(
    () => (follow ? picks.filter((p) => reasonOf(p, follow) !== null) : picks),
    [picks, follow],
  );
  const mineOnly = scope === "mine" && follow !== null;
  const shown = mineOnly ? own : picks;
  // Pages of 15 (REVIEW point 13); back to the first whenever the filters or the scope change.
  const paged = usePaged(shown, `${JSON.stringify(toQuery(filters))}|${scope}`);
  const refreshing = query.isPlaceholderData;
  const asOf = query.data?.meta.data_as_of ?? null;
  const admin = useAuth().showAdmin;
  const filtered = !isDefault(filters);
  const loaded = !!board && !query.isError && !undecided;
  // Nothing at all in the window and no filter set: a filter panel would only be noise.
  // The empty state offers the one choice that can still help - looking further ahead.
  const bare = loaded && !filtered && picks.length === 0;
  const widest = WINDOWS[WINDOWS.length - 1] ?? DEFAULT_FILTERS.hours;

  const reset = (
    <button
      type="button"
      onClick={() => onChange(DEFAULT_FILTERS)}
      data-testid="filters-reset"
      className="tap-y relative inline-flex h-9 items-center gap-1.5 rounded-full border border-border-strong px-3 text-xs font-medium text-foreground transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <RotateCcw aria-hidden className="h-3.5 w-3.5" />
      {t("picks.filters.reset")}
    </button>
  );

  let body: ReactNode;
  if (query.isPending || undecided) {
    body = <CardsSkeleton count={6} />;
  } else if (query.isError) {
    body = (
      <Card>
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (picks.length === 0) {
    const widen =
      filters.hours < widest ? (
        <button
          type="button"
          onClick={() => onChange({ ...filters, hours: widest })}
          data-testid="picks-widen"
          className="tap-y relative inline-flex h-9 items-center rounded-full border border-border-strong px-4 text-xs font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("picks.all.widen", { days: Math.round(widest / 24) })}
        </button>
      ) : undefined;
    body = (
      <div data-guide="picks-empty">
        <Card>
          <EmptyState
            compact
            icon={<ListFilter aria-hidden className="h-5 w-5" />}
            title={emptyReason(board?.reason ?? "no_qualified_picks")}
            body={
              withheld > 0
                ? t("picks.withheld", { count: withheld })
                : filtered
                  ? undefined
                  : t("picks.all.emptyBody")
            }
            action={filtered ? reset : widen}
          />
        </Card>
      </div>
    );
  } else if (mineOnly && own.length === 0) {
    // Never «no picks» while there are some: the others are counted and one tap away.
    body = (
      <div data-testid="picks-mine-empty" data-guide="picks-empty">
        <Card>
          <EmptyState
            compact
            icon={<ListFilter aria-hidden className="h-5 w-5" />}
            title={t(follow.suggested ? "picks.mine.emptySuggested" : "picks.mine.empty")}
            body={t("picks.mine.others", { count: picks.length })}
            action={
              <button
                type="button"
                onClick={() => onScope("all")}
                data-testid="picks-mine-see-all"
                className="tap-y relative inline-flex h-9 items-center rounded-full border border-border-strong px-4 text-xs font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {t("picks.mine.seeAll", { count: picks.length })}
              </button>
            }
          />
        </Card>
      </div>
    );
  } else {
    body = (
      <>
        {/* lámina K01: the rest of the window as one compact table; each row opens in place to its whole card */}
        <div
          aria-busy={refreshing}
          data-testid="picks-list"
          data-guide="picks-list"
          className={cn("transition-opacity", refreshing && "opacity-60")}
        >
          <SelectionsTable
            picks={paged.items}
            shadow={shadow}
            why={
              follow
                ? (pick) => {
                    const why = whyOf(reasonOf(pick, follow), follow.suggested);
                    return why ? (
                      <WhyChip why={why} testId="pick-why" className="text-micro" />
                    ) : null;
                  }
                : undefined
            }
          />
        </div>
        {withheldNote}
        <Pager
          paged={paged}
          className="pt-1"
          onChange={() =>
            document.getElementById("picks-all")?.scrollIntoView({ behavior: "smooth" })
          }
        />
      </>
    );
  }

  return (
    <section className="scroll-mt-20 space-y-3" id="picks-all" data-testid="picks-all">
      <BlockHeader
        title={t("picks.all.title")}
        subtitle={bare ? undefined : t("picks.all.subtitle")}
        icon={<ListFilter aria-hidden className="h-4 w-4 text-primary" />}
        shadow={shadow}
      />
      {filtered || (loaded && !bare) ? (
        <>
          <PicksFilters
            filters={filters}
            onChange={onChange}
            competitions={board?.competitions ?? []}
          />
          {/* Below 1024 px the same filters in the «Filtros» sheet (plan UX, A15). */}
          <div className="flex lg:hidden">
            <FilterSheet
              testId="picks-filters-sheet"
              guide="picks-filters"
              active={activeCount(filters)}
              onReset={() => onChange(DEFAULT_FILTERS)}
              showLabel={loaded ? t("picks.filters.show", { count: shown.length }) : undefined}
            >
              <PicksFilterFields
                filters={filters}
                onChange={onChange}
                competitions={board?.competitions ?? []}
              />
            </FilterSheet>
          </div>
        </>
      ) : null}
      {loaded && picks.length > 0 && follow ? (
        <ScopeSwitch
          value={scope}
          onChange={onScope}
          mine={own.length}
          all={picks.length}
          suggested={follow.suggested}
          ns="picks"
          testId="picks-scope"
        />
      ) : null}
      <div aria-live="polite">
        {loaded && shown.length > 0 ? (
          <div className="flex min-h-9 flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <p className="text-sm font-semibold" data-testid="picks-count">
              {t("picks.count", { count: shown.length })}
            </p>
            <div className="flex flex-wrap items-center gap-3">
              {asOf && admin ? (
                <span className="inline-flex items-center gap-1 text-caption text-muted-foreground">
                  <Clock aria-hidden className="h-3 w-3" />
                  {t("picks.pricesUpdated", { when: formatRelative(asOf) })} · {formatTime(asOf)}
                </span>
              ) : asOf && isDelayed("day", asOf) ? (
                <DataDelayed />
              ) : null}
              {filtered ? reset : null}
            </div>
          </div>
        ) : null}
      </div>
      {body}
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

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <span aria-hidden className="text-label text-subtle-foreground">
        {label}
      </span>
      {children}
    </div>
  );
}

function PicksFilterFields({
  filters,
  onChange,
  competitions,
}: {
  filters: PickFilters;
  onChange: (next: PickFilters) => void;
  competitions: CompetitionBadge[];
}) {
  const set = (patch: Partial<PickFilters>) => onChange({ ...filters, ...patch });
  const markets: ChipOption<string>[] = [
    { value: "all", label: t("common.all") },
    ...MARKETS.map((m) => ({ value: m, label: marketShort(m) })),
  ];
  const odds: ChipOption<OddsRange>[] = ODDS_RANGE_KEYS.map((k) => ({
    value: k,
    label: <span className="numeric">{oddsLabel(k)}</span>,
  }));
  const windows: ChipOption<number>[] = WINDOWS.map((h) => ({ value: h, label: windowLabel(h) }));

  return (
    <>
      <CompetitionSelect
        value={filters.competition}
        competitions={competitions}
        onChange={(competition) => set({ competition })}
      />
      <Field label={t("picks.filters.window")}>
        <ChipGroup
          label={t("picks.filters.window")}
          value={filters.hours}
          options={windows}
          onChange={(hours) => set({ hours })}
          testId="filter-window"
        />
      </Field>
      <Field label={t("picks.filters.market")}>
        <ChipGroup
          label={t("picks.filters.market")}
          value={filters.market ?? "all"}
          options={markets}
          onChange={(m) => set({ market: m === "all" ? null : m })}
          testId="filter-market"
        />
      </Field>
      <Field label={t("picks.filters.odds")}>
        <ChipGroup
          label={t("picks.filters.odds")}
          value={filters.odds}
          options={odds}
          onChange={(range) => set({ odds: range })}
          testId="filter-odds"
        />
      </Field>
    </>
  );
}

/** The filters in a card of the page, from 1024 px (below it they are in the «Filtros» sheet). */
function PicksFilters(props: {
  filters: PickFilters;
  onChange: (next: PickFilters) => void;
  competitions: CompetitionBadge[];
}) {
  return (
    <div
      className="hidden rounded-xl border border-border bg-card p-3 sm:p-4 lg:block"
      data-testid="picks-filters"
      data-guide="picks-filters"
    >
      <div className="grid gap-x-6 gap-y-4 md:grid-cols-2">
        <PicksFilterFields {...props} />
      </div>
    </div>
  );
}

function CompetitionSelect({
  value,
  competitions,
  onChange,
}: {
  value: PickFilters["competition"];
  competitions: CompetitionBadge[];
  onChange: (next: PickFilters["competition"]) => void;
}) {
  const options = useMemo(() => {
    const list = competitions.map((c) => ({ id: c.id, name: competitionLabel(c) }));
    // A choice the current window no longer has stays listed, so the select never lies.
    if (value && !list.some((c) => c.id === value.id)) list.unshift(value);
    return list;
  }, [competitions, value]);

  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <label htmlFor={id} className="text-label text-subtle-foreground">
        {t("picks.filters.competition")}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value ? String(value.id) : ""}
          onChange={(e) => {
            const id = Number(e.target.value);
            onChange(options.find((c) => c.id === id) ?? null);
          }}
          data-testid="filter-competition"
          className="h-10 w-full appearance-none truncate rounded-lg border border-border bg-background pl-3 pr-9 text-base text-foreground transition-colors hover:border-border-strong focus:border-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:text-sm pointer-coarse:h-11"
        >
          <option value="">{t("picks.filters.allCompetitions")}</option>
          {options.map((c) => (
            <option key={c.id} value={String(c.id)}>
              {c.name}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
        />
      </div>
    </div>
  );
}
