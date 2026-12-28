/**
 * Matches: every match of the reader's local day, by competition. Live rows take their
 * score and minute from the live follow; the rest comes from the stored fixtures.
 *
 * REVIEW PREDIGOL, point 3: the day chips read Hoy, Mañana and the date after; the list
 * narrows by country, category and a team's name (and still by competition).
 *
 * Plan UX, B2 (section 38): the reader's own come first - by default, once they chose favourites, the day of their leagues
 * and teams, everything one tap away and counted; their leagues lead the list in their order; each match of a team they follow
 * says why. A day without theirs says so and shows their next matches. FBI_PERSONALIZATION=0: the common list.
 *
 * UX-508 (the owner's review of 25-dic, module 2): the big competitions and the reader's own come open and the rest closed, one line each
 * (./open), in an order that does not move during the day (./order); each team with its chance of winning; only the filters that have
 * something that day, in one row; and two columns where there is room.
 *
 * Plan Partidos, F1 (UX-029): a category that does not play that day is ignored, as a country is (P2); the state counts read the other
 * filters (P3); the day and the filters in the URL, what is open in the tab, and «‹ Partidos» back to the same place (P4); one search box
 * for a team or a competition, the filters on as chips, the bar of days and states kept in sight (P3, P6); a search that waits 200 ms
 * and rows drawn again only when they change (P5).
 *
 * UX-568 («Mis casas y mercados»): under each match to come, which of the reader's houses and markets have it, and a chip for them alone.
 */
import {
  useCallback,
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { CalendarX2, ChevronRight, Globe2, Layers, RadioTower, SearchX } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import { t, useI18n } from "@/lib/i18n";
import { dayBounds, formatDateLong, shiftDay, todayKey, zonedInstant } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonBlock } from "@/product/shared/States";
import { FilterSheet, SheetField } from "@/product/shared/FilterSheet";
import { useSearchDraft } from "@/product/shared/useSearchDraft";
import { useStickyHeight } from "@/product/shared/useStickyHeight";
import {
  followFirst,
  followSet,
  defaultScope,
  reasonOf,
  type FollowSet,
  type Scope,
} from "@/product/favorites/follow";
import { NextRow } from "@/product/home/TodayBlocks";
import { placesByMatch } from "@/product/houses/places";
import { useMyPlaces } from "@/product/houses/useMyPlaces";
import { DayList, ownGroup, type DayListView } from "./DayList";
import { rowForecast, rowHasPick } from "./rowForecast";
import { inFacets, type Category } from "./facets";
import {
  AppliedFilters,
  CompetitionPicker,
  DirectoryLink,
  DayNav,
  FacetPicker,
  SearchBox,
  StatusChips,
  type AppliedFilter,
} from "./Filters";
import { groupByCompetition, toItems, wantsLiveBoard, type MatchItem } from "./model";
import { narrowDay } from "./narrow";
import { dayMatchesQuery } from "./query";
import { NO_ROW_PLACES, rowPlaces } from "./sectionSize";
import {
  hasFilters,
  readFolds,
  readView,
  searchOf,
  viewOf,
  writeFolds,
  writeView,
  type MatchesSearch,
  type MatchesView,
} from "./viewState";
import { useGuideScreen } from "@/product/guides/context";

const NO_ROWS: MatchSummary[] = [];
const NO_LIVE: LiveMatch[] = [];
const NO_FOLDS: ReadonlyMap<number, boolean> = new Map();
/** A filter change rewrites the list's own entry of the history: no new entry, no jump to the top, no cross-fade. */
const IN_PLACE = { replace: true, resetScroll: false, viewTransition: false } as const;
/** The buttons of the empty states: 44 px tall, like every control a thumb reaches (plan UX, A15). */
const EMPTY_ACTION =
  "min-h-11 rounded-md border border-border-strong px-4 text-sm font-medium transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function dayTitle(day: string, today: string): string {
  const long = formatDateLong(zonedInstant(day, 12));
  const rel =
    day === today
      ? t("common.day.today")
      : day === shiftDay(today, 1)
        ? t("common.day.tomorrow")
        : day === shiftDay(today, -1)
          ? t("common.day.yesterday")
          : null;
  return rel ? `${rel} · ${long}` : long.charAt(0).toUpperCase() + long.slice(1);
}

/**
 * En vivo is a filter of Partidos (plan UX, A15): with it on, today, the board of the matches in play - their
 * statistics, PrediGol's picks first, every 15 seconds - is one tap further, at its own address (/live).
 */
function LiveBoardLink() {
  return (
    <Link
      to="/live"
      data-testid="matches-live-board"
      className="flex min-h-14 items-center gap-3 rounded-xl border border-primary/30 bg-primary/5 px-3 py-2.5 transition-colors hover:bg-primary/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <RadioTower aria-hidden className="h-5 w-5 shrink-0 text-primary" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">{t("matches.liveBoard.open")}</span>
        <span className="block text-caption text-muted-foreground">
          {t("matches.liveBoard.body")}
        </span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-primary" />
    </Link>
  );
}

function ListSkeleton() {
  return (
    <Loading className="space-y-3">
      {[4, 3, 5].map((rows, i) => (
        <div key={i} className="rounded-xl border border-border bg-card">
          <div className="flex items-center gap-2 border-b border-border/70 px-3 py-3">
            <SkeletonBlock className="h-[18px] w-[18px] rounded-sm" />
            <SkeletonBlock className="h-3.5 w-40" />
            <SkeletonBlock className="ml-auto h-3 w-6" />
          </div>
          <div className="divide-y divide-border/60">
            {Array.from({ length: rows }, (_, j) => (
              <div key={j} className="flex items-center gap-3 px-3 py-3">
                <SkeletonBlock className="h-3.5 w-10" />
                <div className="flex-1 space-y-2 sm:space-y-0">
                  <SkeletonBlock className="h-3.5 w-3/5 sm:w-full" />
                  <SkeletonBlock className="h-3.5 w-1/2 sm:hidden" />
                </div>
                <SkeletonBlock className="h-4 w-12" />
              </div>
            ))}
          </div>
        </div>
      ))}
    </Loading>
  );
}

/** The reader's next matches, from Home's own answer (GET /today): when their day is empty, what comes next. */
function NextOfMine() {
  const today = useQuery(live.today);
  const next = today.data?.data?.following?.next ?? [];
  if (next.length === 0) return null;
  return (
    <div data-testid="matches-next-mine">
      <Card className="overflow-hidden">
        <p className="px-4 pt-3 text-sm font-semibold sm:px-5">{t("matches.mine.next")}</p>
        <ul className="divide-y divide-border/60">
          {next.slice(0, 5).map((n) => (
            <li key={n.fixture_id}>
              <NextRow n={n} />
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

export function MatchesPage() {
  const { locale } = useI18n();
  const today = todayKey();
  const search: MatchesSearch = useSearch({ from: "/matches/" });
  const navigate = useNavigate({ from: "/matches/" });

  // Plan Partidos, P4: the URL says the view. A bare /matches (the menu's link) opens on the view kept for this tab,
  // written into the URL at once; from then on the URL alone decides, so «Limpiar» leaves it bare.
  const [stored] = useState(readView);
  const [scopeChoice, setScopeChoice] = useState<Scope | null>(stored.scope);
  const [housesChoice, setHousesChoice] = useState(stored.houses);
  const [restore, setRestore] = useState<MatchesSearch | null>(() => {
    if (hasFilters(search)) return null;
    const saved = searchOf(stored, today);
    return hasFilters(saved) ? saved : null;
  });
  if (restore !== null && hasFilters(search)) setRestore(null);
  useEffect(() => {
    if (restore) void navigate({ search: restore, ...IN_PLACE });
  }, [restore, navigate]);
  const effective = restore ?? search;
  const view = useMemo(
    () => viewOf(effective, today, scopeChoice, housesChoice),
    [effective, today, scopeChoice, housesChoice],
  );
  useEffect(() => writeView(view), [view]);

  const update = useCallback(
    (patch: Partial<MatchesView>) => {
      const { scope, houses, ...filters } = patch;
      if (scope !== undefined) setScopeChoice(scope);
      if (houses !== undefined) setHousesChoice(houses);
      if (Object.keys(filters).length === 0) return;
      void navigate({
        search: (prev: MatchesSearch) =>
          searchOf({ ...viewOf(prev, today, null), ...filters }, today),
        ...IN_PLACE,
      });
    },
    [navigate, today],
  );

  // «Con pick» (lámina P01): the matches whose Picks tab shows a pick; a view of this visit, not one of the address.
  const [onlyPick, setOnlyPick] = useState(false);
  // What the reader opens and closes: in the whole day, kept for the tab; in what a search or a filter found, while it is on.
  const [folds, setFolds] = useState<ReadonlyMap<number, boolean>>(readFolds);
  useEffect(() => writeFolds(folds), [folds]);
  const [found, setFound] = useState<{ key: string; folds: ReadonlyMap<number, boolean> }>({
    key: "",
    folds: NO_FOLDS,
  });

  const commitQuery = useCallback((query: string) => update({ query }), [update]);
  const [draft, setDraft] = useSearchDraft(view.query, commitQuery);

  const matches = useQuery(dayMatchesQuery(view.day));
  const rows = matches.data?.rows ?? NO_ROWS;
  const needsBoard = useMemo(() => wantsLiveBoard(rows, Date.now()), [rows]);
  const board = useQuery({ ...live.liveBoard, enabled: needsBoard });
  const followed = needsBoard ? (board.data?.data.matches ?? NO_LIVE) : NO_LIVE;

  // A reader's own (the owner's console account sees the common list, as with the welcome and the star).
  const reader = useAuth().user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader });
  const follow = useMemo(
    () => (reader ? followSet(favorites.data) : null),
    [reader, favorites.data],
  );
  // Which houses and markets have each match: asked only for who chose theirs, of a day with matches to come.
  const { mine: myPlaces } = useMyPlaces();
  const span = useMemo(() => dayBounds(view.day), [view.day]);
  const priced = myPlaces !== null && Date.parse(span.to) > Date.now();
  const dayHouses = useQuery({ ...live.dayHouses(span.from, span.to), enabled: priced });
  const places = useMemo(
    () => (priced && dayHouses.data ? placesByMatch(dayHouses.data.data, myPlaces) : NO_ROW_PLACES),
    [priced, dayHouses.data, myPlaces],
  );
  // «En mis casas» of a day that is over, or whose houses could not be read, is ignored, as a facet of another day is
  const onlyHouses = view.houses && priced && dayHouses.data !== undefined;
  // which list it opens on is known with the favourites, and each row's height with the houses: the list keeps its place until then
  const choosing = useHold(reader && favorites.isPending);
  const pricing = useHold(priced && dayHouses.isPending, view.day);
  const undecided = choosing || pricing;
  // Following a league from its star lights it and counts it at once; the order and what is open stay as they are until another day is
  // chosen or the page is opened again: nothing leaves from under the finger.
  const [settled, setSettled] = useState<{ day: string; follow: FollowSet | null } | null>(null);
  if (!undecided && settled?.day !== view.day) setSettled({ day: view.day, follow });
  const placed = settled?.day === view.day ? settled.follow : follow;
  const allItems = useMemo(() => toItems(rows, followed), [rows, followed]);
  const ownItems = useMemo(
    () => (follow ? allItems.filter((it) => reasonOf(it.match, follow) !== null) : allItems),
    [allItems, follow],
  );
  // «Mis favoritos» (AP-P04): it opens on every match unless a favourite plays that day - a page that looks empty is never the first
  // thing a reader sees - and what the reader chose stays. While the favourites are the suggested ones - the first of the list
  // already, and open -, without favourites known or with personalisation off, every match.
  const chosen =
    follow !== null &&
    !follow.suggested &&
    follow.leagues.size + follow.teams.size + follow.playerTeams.size > 0;
  const scope: Scope = chosen
    ? defaultScope(placed, view.scope, placed && !placed.suggested ? ownItems.length : 0)
    : "all";
  const scoped = scope === "mine" ? ownItems : allItems;
  const noPrices = useNoPrices();
  const pickCount = useMemo(
    () => (noPrices ? 0 : scoped.filter(rowHasPick).length),
    [scoped, noPrices],
  );
  const items = useMemo(
    () =>
      onlyPick || onlyHouses
        ? scoped.filter(
            (it) =>
              (!onlyPick || rowHasPick(it)) && (!onlyHouses || rowPlaces(it, places) !== undefined),
          )
        : scoped,
    [scoped, onlyPick, onlyHouses, places],
  );
  // A country, category or competition that does not play this day is ignored (plan Partidos, P2); the state chips
  // count with every other filter on (P3).
  const day = useMemo(
    () =>
      narrowDay(
        items,
        {
          status: view.status,
          country: view.country,
          category: view.category,
          competition: view.competition,
          query: view.query,
        },
        locale,
        {
          international: t("matches.filters.international"),
          category: (key) => t(`matches.category.${key}`),
        },
      ),
    [items, view.status, view.country, view.category, view.competition, view.query, locale],
  );
  const { countries, categories, options, country, category, competition, query, counts } = day;
  const searching = query.length > 0;
  // what «Todos» and «Mis favoritos» would show, with the country, the category, the competition and the search that are on
  const reach = useMemo(() => {
    const passes = (it: MatchItem) => inFacets(it.match, { country, category, competition, query });
    return {
      all: allItems.filter(passes).length,
      mine: chosen ? ownItems.filter(passes).length : null,
      houses: scoped.filter((it) => rowPlaces(it, places) !== undefined && passes(it)).length,
    };
  }, [allItems, ownItems, scoped, places, chosen, country, category, competition, query]);
  const groups = useMemo(
    () => followFirst(groupByCompetition(day.visible, locale), placed, ownGroup(placed)),
    [day.visible, locale, placed],
  );

  const filtered =
    view.status !== "all" ||
    competition !== null ||
    searching ||
    country !== null ||
    category !== null ||
    onlyPick ||
    onlyHouses;
  const listKey = JSON.stringify([view, scope, onlyPick]);
  // The bar, the filters and the counts answer the finger at once; the list, up to a thousand rows, comes right behind (UX-489)
  const list = useMemo<DayListView>(
    () => ({ groups, follow: placed, places, whole: !filtered, key: listKey }),
    [groups, placed, places, filtered, listKey],
  );
  const drawn = useDeferredValue(list);
  // whether some row carries percents, and whether one of them is a preliminary one: the note above the list says what they are
  const percents = useMemo(() => {
    const found = drawn.groups.flatMap((g) => g.items.flatMap((it) => rowForecast(it) ?? []));
    return found.length > 0 ? { preliminary: found.some((f) => f.preliminary) } : null;
  }, [drawn]);
  // the guide rests on the list: it comes up once it is drawn
  useGuideScreen("matches", { ready: !matches.isPending && !undecided && drawn === list });
  const toggle = useCallback(
    (id: number, open: boolean) => {
      const put = (prev: ReadonlyMap<number, boolean>) => new Map(prev).set(id, open);
      if (!filtered) setFolds(put);
      else
        setFound((prev) => ({
          key: listKey,
          folds: put(prev.key === listKey ? prev.folds : NO_FOLDS),
        }));
    },
    [filtered, listKey],
  );
  // a league followed from its star does not change which list is on the screen
  const keepScope = useCallback(() => update({ scope }), [update, scope]);
  const showAll = useCallback(() => {
    setOnlyPick(false);
    update({ status: "all", scope: "all", houses: false });
  }, [update]);
  const clearFilters = useCallback(() => {
    setDraft("");
    setOnlyPick(false);
    update({
      status: "all",
      competition: null,
      query: "",
      country: null,
      category: null,
      houses: false,
    });
  }, [update, setDraft]);
  const resetFacets = useCallback(() => {
    setDraft("");
    update({ competition: null, query: "", country: null, category: null });
  }, [update, setDraft]);
  const onSearch = useCallback(
    (next: string) => {
      setDraft(next);
      // the box's «×»: the whole day back at once
      if (!next.trim()) commitQuery("");
    },
    [setDraft, commitQuery],
  );

  const page = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  useStickyHeight("--matches-bar-h", page, bar);

  let body: ReactNode;
  if (matches.isPending || undecided) {
    body = <ListSkeleton />;
  } else if (matches.isError && !matches.data) {
    body = (
      <Card>
        <ErrorState error={matches.error} onRetry={() => void matches.refetch()} />
      </Card>
    );
  } else if (rows.length === 0) {
    body = (
      <Card>
        <EmptyState
          icon={<CalendarX2 aria-hidden className="h-6 w-6" />}
          title={t("matches.empty.dayTitle")}
          body={t("matches.empty.dayBody")}
          action={
            view.day !== today ? (
              <button type="button" onClick={() => update({ day: today })} className={EMPTY_ACTION}>
                {t("matches.empty.goToday")}
              </button>
            ) : null
          }
        />
      </Card>
    );
  } else if (scope === "mine" && ownItems.length === 0) {
    body = (
      <div className="space-y-3">
        <div data-testid="matches-mine-empty">
          <Card>
            <EmptyState
              icon={<CalendarX2 aria-hidden className="h-6 w-6" />}
              title={t(view.day === today ? "matches.mine.emptyToday" : "matches.mine.emptyDay")}
              body={t("matches.mine.others", { count: allItems.length })}
              action={
                <button
                  type="button"
                  onClick={showAll}
                  data-testid="matches-mine-see-all"
                  className={EMPTY_ACTION}
                >
                  {t("matches.mine.seeAll")}
                </button>
              }
            />
          </Card>
        </div>
        <NextOfMine />
      </div>
    );
  } else if (groups.length === 0) {
    body = (
      <Card>
        <EmptyState
          icon={<SearchX aria-hidden className="h-6 w-6" />}
          title={t("matches.empty.filtersTitle")}
          body={t("matches.empty.filtersBody")}
          action={
            <button type="button" onClick={clearFilters} className={EMPTY_ACTION}>
              {t("matches.filters.clear")}
            </button>
          }
        />
      </Card>
    );
  } else if (drawn.groups.length === 0) {
    body = <ListSkeleton />;
  } else {
    body = (
      <div className="space-y-2">
        {percents !== null ? (
          <p className="text-caption text-muted-foreground" data-testid="matches-chances-note">
            {t("matches.row.note")}
            {percents.preliminary ? ` ${t("matches.row.notePreliminary")}` : null}
          </p>
        ) : null}
        <DayList
          view={drawn}
          folds={drawn.whole ? folds : found.key === drawn.key ? found.folds : NO_FOLDS}
          onToggle={toggle}
          onStar={keepScope}
          behind={drawn !== list}
        />
      </div>
    );
  }

  // The four facets - a team or a competition, the country, the category, the competition: in a row from 1024 px, in the
  // «Filtros» sheet below it (plan UX, A15); the day and the state chips (En vivo among them) stay on the page.
  const facetsOn =
    (country !== null ? 1 : 0) +
    (category !== null ? 1 : 0) +
    (competition !== null ? 1 : 0) +
    (searching ? 1 : 0);
  const shown = groups.reduce((n, g) => n + g.items.length, 0);
  const applied: AppliedFilter[] = [];
  if (country !== null) {
    applied.push({
      key: "country",
      label: countries.find((c) => c.key === country)?.label ?? country,
      onRemove: () => update({ country: null }),
    });
  }
  if (category !== null) {
    applied.push({
      key: "category",
      label: t(`matches.category.${category}`),
      onRemove: () => update({ category: null }),
    });
  }
  if (competition !== null) {
    applied.push({
      key: "competition",
      label: options.find((o) => o.id === competition)?.label ?? String(competition),
      onRemove: () => update({ competition: null }),
    });
  }
  if (searching) {
    applied.push({
      key: "query",
      label: t("matches.filters.query", { query }),
      onRemove: () => {
        setDraft("");
        update({ query: "" });
      },
    });
  }
  // The pickers live in the «Filtros» sheet, where their name is written above them: while nothing is chosen they say
  // «Todos los países» instead of repeating «País».
  const countryPicker = (sheet: boolean) => (
    <FacetPicker<string>
      label={t("matches.filters.country")}
      anyLabel={t("matches.filters.allCountries")}
      emptyText={sheet ? t("matches.filters.allCountries") : undefined}
      value={country}
      options={countries}
      onChange={(c) => update({ country: c, competition: null })}
      icon={<Globe2 />}
      testId="country-select"
    />
  );
  const categoryPicker = (sheet: boolean) => (
    <FacetPicker<Category>
      label={t("matches.filters.category")}
      anyLabel={t("matches.filters.allCategories")}
      emptyText={sheet ? t("matches.filters.allCategories") : undefined}
      value={category}
      options={categories}
      onChange={(c) => update({ category: c, competition: null })}
      icon={<Layers />}
      testId="category-select"
    />
  );
  const competitionPicker = (sheet: boolean) => (
    <CompetitionPicker
      value={competition}
      options={options}
      onChange={(c) => update({ competition: c })}
      emptyText={sheet ? t("matches.filters.allCompetitions") : undefined}
    />
  );
  const searchBox = (
    <SearchBox
      value={draft}
      onChange={onSearch}
      placeholder={t("matches.filters.searchAnyPlaceholder")}
      label={t("matches.filters.searchAny")}
    />
  );

  return (
    <div ref={page} className="space-y-4">
      {/* Lámina P01 (390 y escritorio): «Filtros» beside the title at every width - the search, the country, the category
          and the competition in its sheet (P02) - and the bar below keeps the days and the states. */}
      <PageTitle
        quiet
        guide="matches"
        title={t("nav.matches")}
        subtitle={
          <>
            {dayTitle(view.day, today)}
            {rows.length > 0 ? (
              // on a phone it would take a line of its own: the chips and the competitions say it
              <span className="max-sm:hidden">
                {" · "}
                {t("matches.group.count", { count: rows.length })}
              </span>
            ) : null}
          </>
        }
        right={
          <FilterSheet
            testId="matches-filters"
            everywhere
            active={facetsOn}
            onReset={resetFacets}
            showLabel={matches.data ? t("matches.filters.show", { count: shown }) : undefined}
          >
            <SheetField label={t("matches.filters.teamOrCompetition")}>{searchBox}</SheetField>
            <SheetField label={t("matches.filters.country")}>{countryPicker(true)}</SheetField>
            <SheetField label={t("matches.filters.category")}>{categoryPicker(true)}</SheetField>
            <SheetField label={t("matches.filters.competition")}>
              {competitionPicker(true)}
            </SheetField>
          </FilterSheet>
        }
      />

      {/* The days and the states stay in sight while the list scrolls (plan Partidos, P3); held sideways, a phone
          keeps its little height for the list. */}
      <div
        ref={bar}
        role="region"
        aria-label={t("matches.bar.label")}
        data-testid="matches-bar"
        className="top-sticky sticky z-20 -mx-4 space-y-2 bg-background/95 px-4 py-2 backdrop-blur short:static"
      >
        <DayNav day={view.day} today={today} onChange={(day) => update({ day })} />
        <StatusChips
          status={view.status}
          counts={matches.data && !undecided ? counts : null}
          total={reach.all}
          mine={reach.mine}
          scope={scope}
          houses={priced && !dayHouses.isError ? reach.houses : null}
          onlyHouses={onlyHouses}
          picks={matches.data && !undecided ? pickCount : 0}
          onlyPick={onlyPick}
          // today there is nearly always more than one state: its row keeps its place while the day is read
          expected={view.day === today}
          onAll={showAll}
          onMine={() => update({ scope: scope === "mine" ? "all" : "mine" })}
          onHouses={() => update({ houses: !onlyHouses })}
          onStatus={(status) => update({ status })}
          onPick={() => setOnlyPick((v) => !v)}
        />
      </div>
      {rows.length > 0 ? (
        // the filters of the sheet that are on; a chip of the row above goes with «Todos»
        <AppliedFilters filters={applied} onClear={clearFilters} />
      ) : null}

      {view.status === "live" && view.day === today && counts.live > 0 ? <LiveBoardLink /> : null}
      {body}
      <DirectoryLink />
    </div>
  );
}
