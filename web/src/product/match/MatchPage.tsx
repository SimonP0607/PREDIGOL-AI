/**
 * The Match Center as the product shows it (plan UX, A9; section 25): the match at a glance, then Resumen (adapted to before,
 * during and after the match: UX-275), Análisis PrediGol (the chronicle before, the reading kept apart during, what happened
 * and the forecast against the result after), Estadísticas, Mercados, Alineaciones and Noticias. SUPER_ADMIN also gets "Avanzado / Auditoría", the research view.
 */
import { Suspense, useEffect, useRef, type KeyboardEvent, type ReactNode } from "react";
import { Link, useParams, useRouter } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, SearchX, ShieldCheck } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import { LiveApiError } from "@/lib/api/v1/client";
import { useAhead } from "@/lib/api/ahead";
import {
  useAuth,
  useMatchVizSwitches,
  useNoPrices,
  usePreviewParam,
} from "@/lib/auth/AuthProvider";
import { bringAhead, lazily, onDemand, type OnDemand } from "@/lib/onDemand";
import { useScrollCue } from "@/lib/scrollCue";
import { useHold } from "@/lib/useHold";
import { useNamedTab } from "@/lib/useNamedTab";
import { Card, EmptyState, ErrorState, SkeletonBlock, LoadingBlock } from "@/product/shared/States";
import { buttonVariants } from "@/components/ui/button";
import type { MatchCtx, TabKey } from "./context";
import { MatchHeader } from "./MatchHeader";
import { ShareMatch } from "./ShareMatch";
import { ReportWrongData } from "@/product/support/ReportWrongData";
import { askAgainFor, lastSeen, matchPhase, pastItsHour, phaseSeen, shownScore } from "./model";
import { SummaryTab } from "./SummaryTab";
import { useNews } from "@/product/news/useNews";
import { broughtBy, useAvailabilityPending, useMatchAvailability } from "./stats/coverage";
import { keepSteps } from "@/product/home/newcomer";
import { useHasChronicle } from "@/product/reading/useReading";
import { sectionsFor, tabsFor, tabsForCoverage, useMatchTab, withoutForecast } from "./useMatchTab";
import { originOf, track } from "@/lib/track";
import { openedFromList } from "@/product/matches/backToList";
import { GuideButton } from "@/product/guides/GuideButton";
import { useGuideScreen } from "@/product/guides/context";
import { BACK_LINK } from "@/components/layout/nav";
import { OfSide } from "@/product/shared/Women";
import { withoutUntouched } from "@/product/shared/leagueTable";

// the research view of the match, for the admin alone: a reader does not download it (UX-349)
const AdvancedTab = lazily(() => import("./AdvancedTab").then((m) => ({ default: m.AdvancedTab })));

/** What a section shows while its code comes, the first time it is opened. */
function SectionSkeleton() {
  return (
    <Loading className="space-y-4">
      <SkeletonBlock className="h-40" />
      <SkeletonBlock className="h-64" />
    </Loading>
  );
}

/** Each section but the Resumen comes when it is opened (UX-364): most readers of a match never see the charts of its figures. */
const SECTIONS: Partial<Record<TabKey, OnDemand<{ ctx: MatchCtx }>>> = {
  analysis: onDemand(() => import("./AnalysisTab").then((m) => m.AnalysisTab), <SectionSkeleton />),
  stats: onDemand(() => import("./StatsTab").then((m) => m.StatsTab), <SectionSkeleton />),
  markets: onDemand(() => import("./MarketsTab").then((m) => m.MarketsTab), <SectionSkeleton />),
  lineups: onDemand(() => import("./LineupsTab").then((m) => m.LineupsTab), <SectionSkeleton />),
  news: onDemand(
    () => import("@/product/news/NewsTab").then((m) => m.NewsTab),
    <SectionSkeleton />,
  ),
};

/**
 * «‹ Partidos»: back through the history when the match was opened from the list (plan Partidos, P4), so the list
 * comes back with its filters and its scroll; a link to the list otherwise.
 */
function BackLink() {
  const router = useRouter();
  const { fixtureId } = useParams({ strict: false });
  return (
    <Link
      to="/matches"
      onClick={(e) => {
        const id = Number(fixtureId);
        if (
          e.defaultPrevented ||
          e.button !== 0 ||
          e.metaKey ||
          e.ctrlKey ||
          e.shiftKey ||
          e.altKey
        )
          return;
        if (!Number.isSafeInteger(id) || !openedFromList(id)) return;
        e.preventDefault();
        router.history.back();
      }}
      className={BACK_LINK}
    >
      <ChevronLeft aria-hidden className="h-5 w-5" />
      {t("match.back")}
    </Link>
  );
}

/** What says that the reader has taken the page in hand. */
const TAKEN = ["wheel", "touchstart", "pointerdown", "keydown"] as const;

/**
 * Brings a block of the section that is opening to the top of the screen and keeps it there for two seconds, while the ones over it
 * arrive with their data - or until the reader moves the page, which is theirs from then on. At once: the section is new, there is
 * nothing to travel through.
 */
function bringBlock(block: string): void {
  const until = Date.now() + 2_000;
  let timer = 0;
  const stop = () => {
    window.clearTimeout(timer);
    for (const e of TAKEN) window.removeEventListener(e, stop);
  };
  const look = () => {
    const el = document.querySelector<HTMLElement>(`[role="tabpanel"] [data-block="${block}"]`);
    if (el && el.getClientRects().length > 0) {
      // the line that was tapped is gone with its section: a keyboard and a screen reader go on from the block
      if (!el.contains(document.activeElement)) {
        el.tabIndex = -1;
        el.focus({ preventScroll: true });
      }
      el.scrollIntoView({ block: "start" });
    }
    if (Date.now() < until) timer = window.setTimeout(look, 80);
    else stop();
  };
  for (const e of TAKEN) window.addEventListener(e, stop, { passive: true });
  timer = window.setTimeout(look, 0);
}

function PageSkeleton() {
  return (
    <Loading className="space-y-4">
      <SkeletonBlock className="h-5 w-24" />
      <Card className="px-4 py-5 sm:px-6">
        <SkeletonBlock className="h-3 w-44" />
        <div className="mt-6 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-4">
          {[0, 1].map((i) => (
            <div key={i} className={cn("flex flex-col items-center gap-2", i === 1 && "order-3")}>
              <SkeletonBlock className="h-14 w-14 rounded-full" />
              <SkeletonBlock className="h-4 w-20 max-w-full" />
            </div>
          ))}
          <SkeletonBlock className="order-2 h-10 w-24" />
        </div>
      </Card>
      <SkeletonBlock className="h-11 w-full" />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <SkeletonBlock className="h-72" />
        <SkeletonBlock className="h-72" />
      </div>
    </Loading>
  );
}

function NotFound() {
  return (
    <div className="space-y-4">
      <BackLink />
      <Card>
        <EmptyState
          page
          icon={<SearchX aria-hidden className="h-7 w-7" />}
          title={t("match.notFound.title")}
          body={t("match.notFound.body")}
          action={
            <Link
              to="/matches"
              className="tap-y relative inline-flex min-h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              {t("match.notFound.action")}
            </Link>
          }
        />
      </Card>
    </div>
  );
}

/** How many stories the match has, beside «Noticias» (sheet P11); nothing while it loads, fails or has none. */
function NewsCount({ fixtureId }: { fixtureId: string }) {
  const news = useNews(fixtureId);
  const count =
    news.status === "success" && news.envelope.status === "ok"
      ? (news.envelope.data?.items.length ?? 0)
      : 0;
  if (count === 0) return null;
  return (
    <span
      data-testid="match-tab-news-count"
      className="numeric flex h-5 min-w-5 items-center justify-center rounded-full bg-elevated px-1.5 text-micro font-semibold text-muted-foreground"
    >
      {count}
      <span className="sr-only"> {t("match.tabs.newsCount", { count })}</span>
    </span>
  );
}

function TabBar({
  fixtureId,
  tabs,
  active,
  onSelect,
  live: isLive,
}: {
  fixtureId: string;
  tabs: readonly TabKey[];
  active: TabKey;
  onSelect: (tab: TabKey) => void;
  live: boolean;
}) {
  const listRef = useRef<HTMLDivElement>(null);
  useScrollCue(listRef);

  // On a phone the strip scrolls: keep the open tab in sight (the page itself does not move).
  useEffect(() => {
    const list = listRef.current;
    const tab = list?.querySelector<HTMLElement>('[aria-selected="true"]');
    if (!list || !tab) return;
    const l = list.getBoundingClientRect();
    const r = tab.getBoundingClientRect();
    if (r.left < l.left) list.scrollLeft -= l.left - r.left + 16;
    else if (r.right > l.right) list.scrollLeft += r.right - l.right + 16;
  }, [active]);

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const i = tabs.indexOf(active);
    const next =
      e.key === "ArrowRight"
        ? (i + 1) % tabs.length
        : e.key === "ArrowLeft"
          ? (i - 1 + tabs.length) % tabs.length
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? tabs.length - 1
              : -1;
    const key = tabs[next];
    if (next < 0 || !key) return;
    e.preventDefault();
    onSelect(key);
    document.getElementById(`match-tab-${key}`)?.focus();
  }

  return (
    <div className="top-sticky sticky z-20 -mx-4 bg-background/90 px-4 backdrop-blur">
      <div
        ref={listRef}
        role="tablist"
        data-guide="match-tabs"
        aria-label={t("match.tabs.label")}
        onKeyDown={onKeyDown}
        // scroll-strip + useScrollCue: on a phone the edge fades where more tabs wait ("Alineaciones" at 390 px).
        className="scroll-strip flex border-b border-border sm:gap-1"
      >
        {tabs.map((key) => {
          const selected = key === active;
          return (
            <button
              key={key}
              id={`match-tab-${key}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`match-panel-${key}`}
              // the owner's research view is no tab: while it is open none is chosen and the first takes the keyboard
              tabIndex={selected || (!tabs.includes(active) && key === tabs[0]) ? 0 : -1}
              onClick={() => onSelect(key)}
              onPointerEnter={() => bringAhead(SECTIONS[key])}
              onFocus={() => bringAhead(SECTIONS[key])}
              className={cn(
                "relative flex min-h-11 flex-1 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap px-2 text-[0.8125rem] font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:flex-none sm:px-3 sm:text-sm",
                selected ? "text-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t(`match.tabs.${key}`)}
              {key === "news" ? <NewsCount fixtureId={fixtureId} /> : null}
              {key === "summary" && isLive ? (
                <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-primary" />
              ) : null}
              {selected ? (
                <span
                  aria-hidden
                  className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-primary"
                />
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function MatchPage({ fixtureId }: { fixtureId: string }) {
  const auth = useAuth();
  const valid = /^\d+$/.test(fixtureId);
  // A finished match does not change minute to minute: no polling once it is over.
  const view = useQuery({
    ...live.matchView(fixtureId),
    enabled: valid,
    refetchInterval: (q) => (q.state.data?.data.match.status_group === "finished" ? false : 60_000),
  });
  const named = view.data?.data.match;
  useNamedTab(named && `${named.home.name} – ${named.away.name}`);
  // the forecast and the reading, which its first two tabs open on: asked for with the match and not after it
  const preview = usePreviewParam();
  useAhead(
    fixtureId,
    [live.matchForecast(fixtureId, preview), live.matchReading(fixtureId, preview)],
    valid,
  );
  const center = useQuery({
    ...live.center(fixtureId),
    enabled: valid,
    refetchInterval: (q) => {
      const known = view.data?.data.match;
      const seen = known && phaseSeen(known, lastSeen(q.state.data?.data));
      return askAgainFor(
        seen === "live" ? seen : q.state.data?.data?.status_group,
        (known ? Date.parse(known.kickoff_at) : NaN) - Date.now(),
      );
    },
  });
  const snapshot = lastSeen(center.data?.data);
  const knownPhase = view.data ? phaseSeen(view.data.data.match, snapshot) : null;
  // plan PM, PM-14-02 (láminas I01 and I04): with FBI_MATCH_COVERAGE on, the tabs C-16 leaves - the same order, none that would
  // open on nothing; off (or C-16 silent), the six as always
  const { coverage } = useMatchVizSwitches();
  const availability = useMatchAvailability(fixtureId);
  const shownMarkets = view.data?.data.markets;
  const pricesShown = shownMarkets?.status === "ok" && (shownMarkets.data?.length ?? 0) > 0;
  const noPrices = useNoPrices();
  const played =
    knownPhase === "finished" || knownPhase === "awaiting" || knownPhase === "abandoned";
  // a match without PrediGol's forecast keeps Análisis when it has its chronicle: it is read whole there (UX-459)
  const chronicle = useHasChronicle(fixtureId, valid && coverage && withoutForecast(availability));
  // what the match itself brought: C-16 learns of it the night after it is played (UX-646)
  const brought = broughtBy(center.data?.data);
  const tabs = coverage
    ? tabsForCoverage(availability, {
        pricesShown,
        noPrices,
        played,
        chronicle: chronicle === true,
        lineups: brought.has("lineups"),
      })
    : tabsFor(noPrices);
  // Which sections the match has is known when C-16 answers (and the chronicle, or the match's sheet, where they decide): the bar keeps
  // its place without names until then, two seconds at most, so none changes place under a finger (UX-485)
  const availabilityPending = useAvailabilityPending(fixtureId);
  const undecided = useHold(
    coverage &&
      (availabilityPending ||
        chronicle === undefined ||
        (center.isPending && !tabs.includes("lineups"))),
    fixtureId,
  );
  // the guide rests on that bar: it comes up once its names are there
  useGuideScreen("match", { ready: valid && !view.isPending && !undecided });
  // a match only the odds follow has no statistics to open on: it opens where one still to be played does
  const recorded = view.data ? matchPhase(view.data.data.match) : null;
  const [tab, setTab] = useMatchTab(
    fixtureId,
    sectionsFor(auth.showAdmin, tabs),
    recorded,
    center.data?.data ? !brought.has("team_stats") : center.isPending ? null : false,
  );
  // the section a link opens on comes with the match's data, not after it
  useEffect(() => bringAhead(SECTIONS[tab]), [tab]);
  // Plan UX, A6: which matches readers open, from where, and which sections they read.
  useEffect(() => {
    if (!valid) return;
    track("match_opened", { match_id: Number(fixtureId), origin: originOf() });
    keepSteps(["match"]); // «Mira un partido por dentro» (UX-640) is done, however they came here
  }, [fixtureId, valid]);
  // the names of the sections are the ones the figures always had (decision 11): «postmatch» is still counted when a
  // link or a button asks for it, though it now opens on top of the Resumen
  const openSection = (key: TabKey, block?: string) => {
    if (valid && key !== tab)
      track("match_section_opened", { section: key, match_id: Number(fixtureId) });
    setTab(key);
    if (block) bringBlock(block);
  };

  if (!valid) return <NotFound />;
  if (!view.data) {
    if (view.isError) {
      if (view.error instanceof LiveApiError && view.error.status === 404) return <NotFound />;
      return (
        <div className="space-y-4">
          <BackLink />
          <Card>
            <ErrorState page error={view.error} onRetry={() => void view.refetch()} />
          </Card>
        </div>
      );
    }
    return <PageSkeleton />;
  }

  const { match, venue, markets, price_status: priceStatus = [] } = view.data.data;
  const phase = phaseSeen(match, snapshot);
  const detail = center.data?.data ? pastItsHour(withoutUntouched(center.data.data), phase) : null;
  const ctx: MatchCtx = {
    fixtureId,
    match,
    venue,
    markets,
    priceStatus,
    phase,
    live: snapshot,
    score: shownScore(match, snapshot, phase),
    center: {
      data: detail,
      loading: center.isPending,
      // A failed refresh keeps the last good detail on screen.
      error: center.data ? null : center.isError ? center.error : null,
      status: center.data && !center.data.data ? center.data.status : null,
      retry: () => void center.refetch(),
    },
    showAdmin: auth.showAdmin,
    goTo: openSection,
    tabs,
  };

  const Section = SECTIONS[tab];
  let panel: ReactNode;
  if (tab === "advanced")
    panel = auth.showAdmin ? (
      <Suspense fallback={<LoadingBlock className="h-64" />}>
        <AdvancedTab fixtureId={fixtureId} />
      </Suspense>
    ) : null;
  // the three moments of the match each have their own Resumen; how a match that is over went is the Análisis' (UX-275)
  else panel = Section ? <Section ctx={ctx} /> : <SummaryTab ctx={ctx} />;
  const advanced = tab === "advanced";

  return (
    <OfSide side={match.home.name}>
      <div
        // the tabs stay under the header: a column that goes along stops under both
        className="settles space-y-4 [--column-top:8rem]"
        data-testid="match-center"
        data-phase={phase}
      >
        {/* The «?» of the match (UX-070): the guide of the match again, at the top right as on every screen with one. */}
        <div className="flex items-center justify-between gap-3">
          <BackLink />
          <div className="flex items-center gap-2">
            {/* the owner's research view (decision 11): a button of the page, no longer a tab; the same permission */}
            {auth.showAdmin ? (
              <button
                type="button"
                aria-pressed={advanced}
                onClick={() => openSection(advanced ? "summary" : "advanced")}
                data-testid="match-advanced"
                className={buttonVariants({
                  variant: advanced ? "primary" : "secondary",
                  size: "xs",
                })}
              >
                <ShieldCheck aria-hidden />
                {/* on a phone, the shield alone: with its words the row was 21 px wider than the screen (UX-534) */}
                <span className="max-sm:sr-only">{t("match.tabs.advanced")}</span>
              </button>
            ) : null}
            <ShareMatch
              id={ctx.match.id}
              name={`${ctx.match.home.name} – ${ctx.match.away.name}`}
            />
            <GuideButton guide="match" />
          </div>
        </div>
        <MatchHeader ctx={ctx} />
        <div id="match-tabs-anchor" aria-hidden className="mb-0" />
        {undecided ? (
          <SkeletonBlock className="h-11 w-full" />
        ) : (
          <TabBar
            fixtureId={fixtureId}
            tabs={tabs}
            active={tab}
            onSelect={openSection}
            live={phase === "live"}
          />
        )}
        <div
          {...(advanced
            ? { role: "region", "aria-label": t("match.tabs.advanced") }
            : { role: "tabpanel", "aria-labelledby": `match-tab-${tab}` })}
          id={`match-panel-${tab}`}
          tabIndex={0}
          className="rounded-xl focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          {panel}
        </div>
        <ReportWrongData matchId={Number(fixtureId)} />
      </div>
    </OfSide>
  );
}
