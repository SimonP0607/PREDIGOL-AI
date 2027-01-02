/**
 * Cuotas (UX-514; the owner's review of 25-dic, module 9): the best price of every match of a day and the bookmaker that pays it, in one
 * list - league by league in the order of Partidos, the big ones and the reader's own open. Who wins, the goals and whether both score are a
 * chip each on a phone and the columns of a wide screen; any other of the eighty-odd markets is one tap away («Más mercados») and shows in
 * the same list. A price goes to «Mi parlay»; a match opens every price it has.
 *
 * It takes the place of two views of the same matches - «Por partido» and «Por mercado», with their tabs, two rows of chips and eight
 * filters -, and of the marks that said «valor según PrediGol» of a figure that is the market's.
 */
import { useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronRight, Pause, Play, SearchX, Store, TrendingUp } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { t } from "../oddsText";
import { formatRelative, formatTime } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { CompetitionLogo, CountryFlag } from "@/components/football/Logos";
import { Loading } from "@/components/system/Loading";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { Segmented } from "@/components/ui/segmented";
import { followFirst } from "@/product/favorites/follow";
import { namesOf } from "@/product/houses/names";
import { useGuideScreen } from "@/product/guides/context";
import { countryLabel } from "@/product/matches/country";
import { SearchBox } from "@/product/matches/Filters";
import { limitOf, openByDefault } from "@/product/matches/open";
import { SlipCard } from "@/product/records/SlipCard";
import {
  Card,
  EmptyState,
  ErrorState,
  PageTitle,
  SkeletonBlock,
  StaleNote,
} from "@/product/shared/States";
import { useSearchDraft } from "@/product/shared/useSearchDraft";
import { useStickyHeight } from "@/product/shared/useStickyHeight";
import { DayTabs, dayLabel, nextDayWithPrices } from "./DayTabs";
import { marketTakesParlay } from "../data/legs";
import { periodName, shapeOf } from "../data/markets";
import type { BoardPages, OddsData, OddsMarketInfo } from "../data/model";
import { lineOptions } from "../data/rows";
import { buildTabs, periodOf, searchMarkets, type TabMarket } from "../data/tabs";
import { AboveFair } from "./AboveFair";
import { Chip } from "./Chip";
import { columnsOf, mainColumns } from "./columns";
import { OddsFilterSheet, withoutFilters } from "./Filters";
import { useAnnouncer, usePriceMoves, useSlipAnnouncer, useWhole } from "./hooks";
import { LineChips } from "./LineChips";
import { MarketPicker } from "./MarketPicker";
import { marketAbout, marketNameOf } from "../data/marketNames";
import { MatchOddsSheet } from "./MatchOddsSheet";
import { minePages } from "./mine";
import {
  aboveFair,
  byHour,
  byLeague,
  filterLines,
  isOwn,
  joinDay,
  MAIN_MARKETS,
  mainOf,
  openHours,
  payingBookmakers,
  type LeagueGroup,
  type MarketPages,
  type OddsLine,
} from "./model";
import { OddsList, type ListGroup } from "./OddsList";
import type { RowsEnv } from "./OddsRows";
import { activeFilters, DAY_ROWS, LONG_ROWS, withMarket, type OddsState } from "./state";

export interface StateChange {
  /** Typing in the search: replace the history entry instead of adding one per pause. */
  replace?: boolean;
}

/** Three columns of prices need this much; under it, a market at a time. In `rem`: a reader's larger letters count. */
const WIDE = "(min-width: 50rem)";

/** Dozens of prices a match: read in short pages, and not again by itself. */
const LONG_SHAPES = new Set(["exact_score", "player", "player_count"]);
function isLong(info: OddsMarketInfo | undefined): boolean {
  return info !== undefined && LONG_SHAPES.has(shapeOf(info));
}

/** While another day or line loads, the answer before stays (dimmed); another market's prices would read wrong under this one's name. */
function sameMarket(board: BoardPages, market: string, period: string): BoardPages {
  const page = board.data?.[0];
  if (!board.isPlaceholderData || (page?.market.key === market && page.period === period))
    return board;
  return { ...board, data: undefined, isPending: true, isPlaceholderData: false };
}

function LeagueHeading({ league: c }: { league: LeagueGroup["competition"] }) {
  const country = countryLabel(c.country, null);
  return (
    <>
      <CompetitionLogo src={c.logo_url} name={c.name} size={18} className="max-[319px]:hidden" />
      <span className="min-w-0 break-words font-display text-[0.8125rem] font-bold leading-tight text-foreground-soft max-[299px]:text-xs">
        {c.name}
        {country && c.flag_url ? (
          // after the last word, wherever the name ends
          <>
            {" "}
            <span className="ml-1 inline-block align-[-0.0625rem]">
              <CountryFlag src={c.flag_url} name={country} height={11} />
            </span>
          </>
        ) : country ? (
          <span className="ml-2 font-sans text-caption font-normal text-muted-foreground">
            {country}
          </span>
        ) : null}
      </span>
    </>
  );
}

function ListSkeleton() {
  return (
    <Loading className="space-y-3">
      {[3, 2].map((rows, i) => (
        <div key={i} className="card-surface">
          <div className="flex items-center gap-2 border-b border-border/70 px-3 py-3">
            <SkeletonBlock className="h-[18px] w-[18px] rounded-sm" />
            <SkeletonBlock className="h-3.5 w-40" />
          </div>
          <div className="divide-y divide-border/60">
            {Array.from({ length: rows }, (_, j) => (
              <div key={j} className="space-y-2.5 px-3 py-3">
                <SkeletonBlock className="h-3.5 w-3/5" />
                <div className="grid grid-cols-3 gap-1.5">
                  {[0, 1, 2].map((k) => (
                    <SkeletonBlock key={k} className="h-12" />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </Loading>
  );
}

const ACTION =
  "tap-y relative inline-flex min-h-10 items-center rounded-full border border-border-strong px-4 text-sm font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

interface Opened {
  line: OddsLine;
  market: string;
  period: string;
}

export function OddsBoard({
  data,
  state,
  onStateChange,
  guide = false,
  sources = false,
  now: fixedNow,
  wide: fixedWide,
}: {
  /** The data layer: one hook per endpoint (a stable object). */
  data: OddsData;
  /** The URL's state (`parseOddsSearch` of the route's search). */
  state: OddsState;
  /** A choice changed it: the route writes `serializeOddsState(next)` to the URL. */
  onStateChange: (next: OddsState, how?: StateChange) => void;
  /** The screen's guide: its «?», and the screen said ready for its steps. */
  guide?: boolean;
  /** «Leídas hace 14 min» leads to where the prices come from. */
  sources?: boolean;
  /** A fixed clock and a fixed width (tests); the real ones otherwise. */
  now?: number;
  wide?: boolean;
}) {
  const { locale } = useI18n();
  const now = fixedNow ?? Date.now();
  const wideScreen = useMediaQuery(WIDE);
  const wide = fixedWide ?? wideScreen;
  const [paused, setPaused] = useState(false);
  const [picking, setPicking] = useState(false);
  const [opened, setOpened] = useState<Opened | null>(null);
  // what the reader opened or closed, of each day and order
  const [folds, setFolds] = useState<ReadonlyMap<string, boolean>>(new Map());
  const [said, announce] = useAnnouncer();
  useSlipAnnouncer(announce);
  const follow = data.useFollow();
  // «Las mías» (UX-568): the same day with what the reader's houses and markets pay
  const places = data.usePlaces();
  const mine = state.houses === "mine" ? places.mine : null;
  const houses = mine !== null;

  // ── the markets on show ────────────────────────────────────────────────────────────────────────────────────────────
  const main = mainOf(state);
  // the main ones: three columns on a wide screen, the chosen one on a phone
  const three = wide ? state.market === null : main !== null;
  const families = data.useFamilies({ day: state.day }, { paused, enabled: true });
  const followed = follow?.families;
  const tabs = useMemo(
    () => buildTabs(families.data?.families, followed),
    [families.data, followed],
  );
  const chosen: TabMarket | null = three
    ? null
    : (tabs.flatMap((x) => x.markets).find((m) => m.key === state.market) ?? null);
  const market = state.market ?? "";
  const period = chosen ? periodOf(chosen, state.period) : (state.period ?? "FT");
  const line = chosen?.info.has_line ? state.line : "main";
  const long = isLong(chosen?.info);

  // each member of OddsData is a hook: always the same ones, in the same order
  const [r, g, b] = MAIN_MARKETS;
  const live = { paused, enabled: three };
  const whole = { day: state.day, period: "FT", limit: DAY_ROWS, houses };
  const result = data.useBoard({ ...whole, market: r.key, line: r.line }, live);
  const goals = data.useBoard({ ...whole, market: g.key, line: g.line }, live);
  const btts = data.useBoard({ ...whole, market: b.key, line: b.line }, live);
  const other = sameMarket(
    data.useBoard(
      { day: state.day, market, period, line, limit: long ? LONG_ROWS : DAY_ROWS, houses },
      { paused: paused || long, enabled: !three && chosen !== null },
    ),
    market,
    period,
  );
  useWhole(result, three);
  useWhole(goals, three);
  useWhole(btts, three);
  useWhole(other, !three && !long);
  const mains = [result, goals, btts];
  const keys = useMemo(
    () => (three ? (wide ? MAIN_MARKETS.map((m) => m.key) : [main ?? r.key]) : [market]),
    [three, wide, main, r.key, market],
  );
  const shown = three
    ? MAIN_MARKETS.flatMap((m, i) => (keys.includes(m.key) ? (mains[i] ?? []) : []))
    : [other];
  const answers = useMemo<MarketPages[]>(
    () =>
      three
        ? [result.data, goals.data, btts.data].flatMap((pages, i) => {
            const m = MAIN_MARKETS[i];
            return m ? [{ key: m.key, pages, selections: m.selections }] : [];
          })
        : [{ key: market, pages: other.data }],
    [three, market, result.data, goals.data, btts.data, other.data],
  );
  const everyone = useMemo(() => joinDay(answers), [answers]);
  const own = useMemo(
    () => (mine ? joinDay(answers.map((x) => ({ ...x, pages: minePages(x.pages, mine) }))) : null),
    [answers, mine],
  );
  const day = own ?? everyone;
  const elsewhere = useMemo(
    () =>
      new Set(own ? everyone.lines.flatMap((l) => Object.keys(l.cells).map((k) => `${l.id}|${k}`)) : []), // prettier-ignore
    [own, everyone],
  );

  // ── loading, failing ───────────────────────────────────────────────────────────────────────────────────────────────
  const asking = three
    ? shown.some((x) => x.isPending)
    : families.isPending || (chosen !== null && other.isPending);
  // the columns come together, two seconds at most: with the first alone, the matches changed place when the others came (UX-488)
  const held = useHold(asking, `${state.day}|${keys.join()}`);
  const pending = held || (asking && everyone.lines.length === 0);
  const failed = !pending && everyone.lines.length === 0 && shown.some((x) => x.isError);
  const dim = shown.some((x) => x.isPlaceholderData);
  const stale = !failed && shown.some((x) => x.isError);
  useGuideScreen("odds", { ready: guide && !pending });

  // ── what the search and the filters leave, in its order ────────────────────────────────────────────────────────────
  const onShow = useMemo(
    () => day.lines.filter((l) => keys.some((k) => l.cells[k])),
    [day.lines, keys],
  );
  const lines = useMemo(
    () => filterLines(onShow, state, follow, keys),
    [onShow, state, follow, keys],
  );
  const filtered = activeFilters(state) > 0;
  // the matches that none of the reader's has: never gone without a word
  const outside = useMemo(
    () =>
      own
        ? Math.max(
            0,
            filterLines(
              everyone.lines.filter((l) => keys.some((k) => l.cells[k])),
              state,
              follow,
              keys,
            ).length - lines.length,
          )
        : 0,
    [own, everyone, state, follow, keys, lines],
  );
  const leagues = useMemo(
    () =>
      state.order === "league"
        ? followFirst(byLeague(lines, locale), follow, (l) => l.items.some((x) => isOwn(x, follow)))
        : [],
    [lines, locale, follow, state.order],
  );
  const hours = useMemo(() => (state.order === "time" ? byHour(lines) : []), [lines, state.order]);
  const byItself = useMemo(
    () =>
      state.order === "league"
        ? openByDefault(leagues, (l) => l.items.some((x) => isOwn(x, follow)))
        : openHours(hours),
    [leagues, hours, follow, state.order],
  );
  const foldKey = (id: number) => `${state.day}|${state.order}|${filtered}|${id}`;
  const isOpen = (group: { id: number }) =>
    folds.get(foldKey(group.id)) ?? (filtered || byItself.has(group.id));
  const groups: ListGroup[] =
    state.order === "league"
      ? leagues.map((l) => ({
          id: l.id,
          heading: <LeagueHeading league={l.competition} />,
          items: l.items,
          // the leagues the reader follows and the ones they opened, whole: they asked for them
          limit:
            filtered ||
            folds.get(foldKey(l.id)) === true ||
            (follow && !follow.suggested && follow.leagues.has(l.id))
              ? undefined
              : limitOf(l),
        }))
      : hours.map((h) => ({
          id: h.id,
          heading: (
            <span className="numeric font-display text-[0.8125rem] font-bold text-foreground-soft">
              {formatTime(h.at)}
            </span>
          ),
          items: h.items,
        }));
  const columns = useMemo(
    () => (three && wide ? mainColumns() : keys.map((k) => columnsOf(k, onShow))),
    [keys, onShow, three, wide],
  );
  const above = useMemo(
    () =>
      three
        ? aboveFair(
            everyone.lines,
            MAIN_MARKETS.map((m) => m.key),
          )
        : [],
    [three, everyone.lines],
  );
  const bookmakers = useMemo(
    () => payingBookmakers(onShow, keys, day.bookmakers),
    [onShow, keys, day.bookmakers],
  );
  const rows = useMemo(
    () => onShow.flatMap((l) => keys.flatMap((k) => l.cells[k]?.row ?? [])),
    [onShow, keys],
  );
  const moved = usePriceMoves(
    rows,
    dim
      ? null
      : `${state.day}|${keys.join()}|${period}|${line}|${mine?.all.map((x) => x.name).join() ?? ""}`,
    Math.max(0, ...shown.map((x) => x.updatedAt)),
  );
  const open = useCallback(
    (at: OddsLine, from: string) => setOpened({ line: at, market: from, period }),
    [period],
  );
  const env: RowsEnv = {
    bookmakers: day.bookmakers,
    now,
    moves: moved.moves,
    version: moved.version,
    columns,
    aside: state.order === "league" ? "time" : "league",
    onOpen: open,
    elsewhere,
  };

  // ── what the reader chooses ────────────────────────────────────────────────────────────────────────────────────────
  const change = (patch: Partial<OddsState>, how?: StateChange) =>
    onStateChange({ ...state, ...patch }, how);
  const commitQuery = useCallback(
    (q: string) => onStateChange({ ...state, q: q.trim() }, { replace: true }),
    [state, onStateChange],
  );
  const [draft, setDraft] = useSearchDraft(state.q.trim(), commitQuery);
  const onSearch = (next: string) => {
    setDraft(next);
    // the box's «×»: the whole day back at once
    if (!next.trim()) commitQuery("");
  };
  const reset = () => {
    setDraft("");
    onStateChange(withoutFilters(state));
  };
  const choose = (m: TabMarket) => {
    setPicking(false);
    // «Quién gana» of the first half is the same market in another period: it opens on its own
    const half = m.defaultPeriod === "FT" ? null : m.defaultPeriod;
    onStateChange(
      withMarket(state, !wide && half === null && m.key === r.key ? null : m.key, { period: half }),
    );
    announce(t("oddspage.picker.chosen", { market: marketNameOf(m.info) }));
  };
  const pause = () => {
    announce(paused ? t("oddspage.update.resumed") : t("oddspage.update.paused"));
    setPaused(!paused);
  };

  const seeAll = () => change({ houses: "all" });

  const days = families.data?.days;
  const next = nextDayWithPrices(state.day, days);
  const page = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  useStickyHeight("--odds-bar-h", page, bar);

  // ── the pieces ─────────────────────────────────────────────────────────────────────────────────────────────────────
  const chips = (
    <ScrollStrip
      role="group"
      aria-label={t("oddspage.market.label")}
      data-testid="odds-markets"
      data-guide="odds-tabs"
      className="flex items-center gap-1.5 py-1 max-[374px]:gap-1"
    >
      {wide ? (
        <Chip
          on={three}
          onClick={() => onStateChange(withMarket(state, null))}
          testId="odds-market-main"
        >
          {t("oddspage.market.main")}
        </Chip>
      ) : (
        MAIN_MARKETS.map((m) => (
          <Chip
            key={m.key}
            on={main === m.key}
            onClick={() =>
              onStateChange(withMarket(state, m.key === r.key ? null : m.key, { line: m.line }))
            }
            testId={`odds-market-${m.word}`}
          >
            {t(`oddspage.market.${m.word}`)}
          </Chip>
        ))
      )}
      <Chip
        on={!three}
        onClick={() => setPicking(true)}
        testId="odds-market-more"
        expanded={picking}
      >
        {!three && chosen
          ? marketNameOf(chosen.info)
          : t(wide ? "oddspage.market.more" : "oddspage.market.moreShort")}
        <ChevronDown aria-hidden className="h-3.5 w-3.5" />
      </Chip>
    </ScrollStrip>
  );

  // the lines of a phone's «Goles» are the goals total's own; any other market, its own
  const info = chosen?.info ?? goals.data?.[0]?.market;
  const linesOnOffer =
    three && !wide && main === g.key
      ? lineOptions(goals.data?.flatMap((p) => p.rows) ?? [])
      : !three && chosen?.info.has_line
        ? lineOptions(other.data?.flatMap((p) => p.rows) ?? [])
        : [];
  const shape = chosen ? shapeOf(chosen.info) : null;
  const periods = chosen && chosen.periods.length > 1 ? chosen.periods : [];
  const choices =
    periods.length > 0 || linesOnOffer.length > 0 ? (
      <div className="space-y-1">
        {periods.length > 0 ? (
          <ScrollStrip
            role="group"
            aria-label={t("oddspage.period.label")}
            data-testid="odds-periods"
            className="flex items-center gap-1.5 py-1"
          >
            {periods.map((p) => (
              <Chip
                key={p.period}
                on={p.period === period}
                onClick={() => onStateChange(withMarket(state, state.market, { period: p.period }))}
                testId={`odds-period-${p.period}`}
              >
                {periodName(p.period)}
              </Chip>
            ))}
          </ScrollStrip>
        ) : null}
        {linesOnOffer.length > 0 && info ? (
          <LineChips
            lines={linesOnOffer}
            value={three ? g.line : line}
            onChange={(l) =>
              onStateChange(withMarket(state, info.key, { period: state.period, line: l }))
            }
            signed={shape === "ah" || shape === "eh"}
            ownLine
          />
        ) : null}
      </div>
    ) : null;

  const heading =
    chosen && !three ? (
      <div data-testid="odds-market-heading">
        <h2 className="text-subheading">{marketNameOf(chosen.info)}</h2>
        <p className="mt-0.5 text-small text-muted-foreground">
          {marketAbout(chosen.info)}
          {marketTakesParlay(chosen.info, period) ? null : (
            <span data-testid="odds-lookup-only"> {t("oddspage.lookupOnly")}</span>
          )}
        </p>
      </div>
    ) : null;

  const readAt =
    day.readAt === null
      ? null
      : t("oddspage.read", { when: formatRelative(new Date(day.readAt).toISOString(), now) });
  const hint = (
    <p
      className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-caption text-muted-foreground"
      data-testid="odds-hint"
    >
      <span>
        {onShow.length > 0 && (three || (chosen && marketTakesParlay(chosen.info, period)))
          ? t("oddspage.tap")
          : null}
      </span>
      {readAt === null ? null : sources ? (
        <Link
          to="/odds/status"
          data-testid="odds-sources"
          className="tap relative inline-flex items-center gap-0.5 rounded-sm hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {readAt}
          <ChevronRight aria-hidden className="h-3.5 w-3.5" />
        </Link>
      ) : (
        <span>{readAt}</span>
      )}
    </p>
  );
  const aboveLine = (className?: string) => (
    <AboveFair
      items={above}
      env={env}
      wide={wide}
      onOpen={open}
      {...(className ? { className } : {})}
    />
  );

  let body: ReactNode;
  if (pending) body = <ListSkeleton />;
  else if (!three && families.isError && !families.data)
    body = (
      <Card>
        <ErrorState error={families.error} onRetry={families.refetch} />
      </Card>
    );
  else if (failed)
    body = (
      <Card>
        <ErrorState
          error={shown.find((x) => x.isError)?.error}
          onRetry={() => shown.forEach((x) => x.refetch())}
        />
      </Card>
    );
  else if (own && onShow.length === 0 && everyone.lines.length > 0)
    body = (
      <Card>
        <EmptyState
          icon={<Store aria-hidden className="h-6 w-6" />}
          title={t("oddspage.mine.emptyTitle")}
          body={t("oddspage.mine.emptyBody")}
          action={
            <button type="button" onClick={seeAll} data-testid="odds-houses-all" className={ACTION}>
              {t("oddspage.mine.seeAll")}
            </button>
          }
        />
      </Card>
    );
  else if (onShow.length === 0) {
    const missing = !three && !chosen;
    body = (
      <Card>
        <EmptyState
          icon={<TrendingUp aria-hidden className="h-6 w-6" />}
          title={
            three
              ? t("oddspage.empty.dayTitle", { day: dayLabel(state.day).toLowerCase() })
              : t("oddspage.empty.marketTitle", { day: dayLabel(state.day) })
          }
          body={t(three ? "oddspage.empty.dayBody" : "oddspage.empty.marketBody")}
          action={
            !three && (missing || line === "main") ? (
              <button
                type="button"
                onClick={() => onStateChange(withMarket(state, null))}
                data-testid="odds-back-to-main"
                className={ACTION}
              >
                {t("oddspage.empty.toMain")}
              </button>
            ) : !three ? (
              <button type="button" onClick={() => change({ line: "main" })} className={ACTION}>
                {t("oddspage.empty.toOwnLine")}
              </button>
            ) : next ? (
              <button
                type="button"
                onClick={() => change({ day: next.key })}
                data-testid="odds-next-day"
                className={ACTION}
              >
                {t("oddspage.day.next", {
                  day: dayLabel(next.key).toLowerCase(),
                  count: next.fixtures,
                })}
              </button>
            ) : undefined
          }
        />
      </Card>
    );
  } else if (lines.length === 0) {
    // «córners» is not a team: what the search names as a market is one tap away
    const hits = searchMarkets(tabs, state.q, 3);
    body = (
      <Card>
        <EmptyState
          icon={<SearchX aria-hidden className="h-6 w-6" />}
          title={t("oddspage.empty.filteredTitle")}
          body={hits.length > 0 ? t("oddspage.empty.market") : t("oddspage.empty.filteredBody")}
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {hits.map((h) => (
                <button
                  key={h.market.key}
                  type="button"
                  onClick={() => {
                    setDraft("");
                    onStateChange(withMarket({ ...state, q: "" }, h.market.key));
                  }}
                  data-testid="odds-market-hit"
                  className={cn(ACTION, "border-primary/45 text-primary")}
                >
                  {marketNameOf(h.market.info)}
                </button>
              ))}
              <button type="button" onClick={reset} className={ACTION}>
                {t("common.filters.reset")}
              </button>
            </div>
          }
        />
      </Card>
    );
  } else
    body = (
      <div
        aria-busy={dim || undefined}
        className={cn("space-y-3 motion-safe:transition-opacity", dim && "opacity-60")}
      >
        {wide && !filtered ? aboveLine("xl:hidden") : null}
        <OddsList
          groups={groups}
          isOpen={isOpen}
          own={(x) => isOwn(x, follow)}
          onToggle={(id, next) => setFolds((prev) => new Map(prev).set(foldKey(id), next))}
          env={env}
          wide={wide}
          after={filtered ? null : aboveLine("mt-2.5")}
        />
      </div>
    );

  return (
    <div ref={page} className="space-y-4" data-testid="odds-page">
      <PageTitle
        {...(guide ? { guide: "odds" as const } : {})}
        title={t("nav.odds")}
        subtitle={
          mine
            ? t("oddspage.mine.subtitle", {
                count: mine.all.length,
                names: namesOf(mine.all.map((x) => x.name)),
              })
            : // a day with no prices yet read «entre 0 casas»: the count only when there is one
              day.bookmakers.size > 1
              ? t("oddspage.subtitle", { count: day.bookmakers.size })
              : t("oddspage.subtitleNone")
        }
        right={
          <OddsFilterSheet
            state={state}
            draft={draft}
            onDraft={onSearch}
            onChange={(patch) => change(patch)}
            onReset={reset}
            // which bookmaker pays the most is a question about all of them
            bookmakers={own ? null : bookmakers}
            follow={follow !== null}
            shown={pending ? null : lines.length}
            search={!wide}
          />
        }
      />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <DayTabs value={state.day} days={days} onChange={(d) => change({ day: d })} />
        {places.mine ? (
          <Segmented<OddsState["houses"]>
            label={t("oddspage.mine.label")}
            value={state.houses}
            onChange={(next) => change({ houses: next, bookmaker: null })}
            testId="odds-houses"
            full={!wide}
            className={wide ? undefined : "w-full"}
            options={[
              { value: "all", label: t("oddspage.mine.all") },
              { value: "mine", label: t("oddspage.mine.mine") },
            ]}
          />
        ) : places.on ? (
          <Link
            to="/profile/$section"
            params={{ section: "houses" }}
            data-testid="odds-houses-choose"
            className="tap-y relative inline-flex min-h-9 items-center gap-1.5 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Store aria-hidden className="h-4 w-4" />
            {t("oddspage.mine.choose")}
          </Link>
        ) : places.waiting ? (
          <span aria-hidden className={wide ? "h-9 w-36" : "h-9 w-full"} />
        ) : null}
        {wide ? (
          <>
            <SearchBox
              value={draft}
              onChange={onSearch}
              placeholder={t("oddspage.filters.search")}
              label={t("oddspage.filters.search")}
              testId="odds-search"
              // beside the days and «Elige tus casas», at 820 px, one letter of it was left: with no room it takes the chips to a line below
              className="min-w-56 lg:w-60"
            />
            <div className="ml-auto min-w-0">{chips}</div>
          </>
        ) : null}
      </div>
      {/* On a phone the market stays in sight while the list scrolls; held sideways, the phone keeps its little height for the list. */}
      {wide ? null : (
        <div
          ref={bar}
          data-testid="odds-bar"
          className="top-sticky sticky z-20 -mx-4 !mt-2 bg-background/95 px-4 py-1 backdrop-blur short:static"
        >
          {chips}
        </div>
      )}
      <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_20rem] xl:items-start xl:gap-6">
        <div className="min-w-0 space-y-3">
          {heading}
          {choices}
          {hint}
          {stale ? <StaleNote onRetry={() => shown.forEach((x) => x.refetch())} /> : null}
          {body}
          {outside > 0 && lines.length > 0 ? (
            <p
              className="flex flex-wrap items-center gap-x-2 gap-y-1 text-small text-muted-foreground"
              data-testid="odds-houses-outside"
            >
              {t("oddspage.mine.outside", { count: outside })}
              <button
                type="button"
                onClick={seeAll}
                className="tap relative font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {t("oddspage.mine.seeAll")}
              </button>
            </p>
          ) : null}
          {!pending && shown.some((x) => x.hasNextPage) ? (
            <div className="flex justify-center">
              <button
                type="button"
                disabled={shown.some((x) => x.isFetchingNextPage)}
                onClick={() =>
                  shown.forEach((x) => (x.hasNextPage ? x.fetchNextPage() : undefined))
                }
                data-testid="odds-more"
                className={cn(ACTION, "disabled:opacity-60")}
              >
                {shown.some((x) => x.isFetchingNextPage) ? t("common.loading") : t("oddspage.more")}
              </button>
            </div>
          ) : null}
          {lines.length > 0 && !long ? (
            // what moves by itself can be stopped (WCAG 2.2.2)
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-caption text-muted-foreground">
              {t(paused ? "oddspage.update.paused" : "oddspage.refresh")}
              <button
                type="button"
                aria-pressed={paused}
                onClick={pause}
                data-testid="odds-pause"
                className="tap relative inline-flex items-center gap-1 rounded-sm font-semibold text-foreground-soft hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {paused ? (
                  <Play aria-hidden className="h-3.5 w-3.5" />
                ) : (
                  <Pause aria-hidden className="h-3.5 w-3.5" />
                )}
                {t(paused ? "oddspage.update.resume" : "oddspage.update.pause")}
              </button>
            </p>
          ) : null}
        </div>
        {/* «Mi parlay» at the side from 1280 px; below it, the floating button opens the same parlay. */}
        <aside
          className="hidden xl:sticky xl:top-20 xl:block xl:space-y-3"
          aria-label={t("records.slip.title")}
        >
          <SlipCard from="xl" />
          {wide && !pending && !filtered ? aboveLine() : null}
        </aside>
      </div>
      <MarketPicker
        open={picking}
        onOpenChange={setPicking}
        tabs={tabs}
        day={state.day}
        pending={families.isPending}
        market={three ? (wide ? null : main) : state.market}
        wide={wide}
        onChoose={choose}
      />
      {opened ? (
        <MatchOddsSheet
          line={opened.line}
          market={opened.market}
          period={opened.period}
          wide={wide}
          mine={mine}
          onClose={() => setOpened(null)}
        />
      ) : null}
      <p aria-live="polite" aria-atomic="true" className="sr-only" data-testid="odds-live">
        {said}
      </p>
    </div>
  );
}
