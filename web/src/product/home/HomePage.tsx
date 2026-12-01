/**
 * Inicio (plan UX, A9 and A10; section 24; closing plan 3.2): «qué hay hoy para mí» in five seconds, with or without picks, in
 * two layers - each a landmark named by its band:
 *
 *   Para ti    only once the reader chose a league, a team, a player or a market (GET /me/today): their next matches, their
 *              news, their players (starter, bench, left out, missing or doubtful), what is at stake, the day's picks that are
 *              theirs - or that none is -, their notices and their results (./ParaTi)
 *   PrediGol   the same for everyone, whatever they follow; nothing of the product is hidden. Top to bottom:
 *
 *     1  Picks del día                the published set with its real state - or why there is none
 *     2  Parlays                      PrediGol's parlays: of the day and multi-day
 *     3  Partidos relevantes          the matches in play with a reason the server chose (final, second leg, a fight for the
 *                                     title / Europe / relegation / promotion, a comeback) - only when there are some
 *     4  Qué se juega                 the matches of the next 36 hours with something at stake, one sentence each (only
 *                                     with content)
 *     5  Noticias                     a summary of three (confirmed or probable, one labelled rumour at most; only with content)
 *     6  En vivo, Últimos resultados  what else is in play, and the last 24 hours' results
 *
 *   «Hoy en las ligas sugeridas» is no longer in this layer (plan de Inicio, D2): it is the same for everyone, so it starts at the
 *   picks, ordered by PrediGol's competition priority. The reader's own matches and news sit in «Para ti» once they chose leagues
 *   or teams. Without favourites, one discreet line, «Elige tus favoritos» (it can be closed), sits on top of this layer. Every block loads, fails and retries on its own: a failure never reads as
 *   an empty list, and an empty block says why in plain words. A reader's page is painted at once: until /me/today, /today, /home
 *   and /daily answer (at most 1.5 s) it shows one block, so «Para ti», the line and the day's picks never push down what is
 *   already painted. Nothing here calls the AI.
 */
import { getDisplay } from "@/lib/display";
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { ChevronRight, Layers, Radio } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import { shiftDay, todayKey } from "@/lib/time";
import { useAuth, useNoPrices, usePreviewParam, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import type { Envelope } from "@/lib/api/v1/types";
import type { Home } from "@/lib/api/v1/types_product";
import type { DailyBoard, ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { Card, ErrorState, SectionHeader, SkeletonBlock } from "@/product/shared/States";
import { PARLAY_ICON, parlayTitle } from "@/product/parlays/parlayText";
import { KindSwitch, kindVisibility } from "@/product/parlays/KindSwitch";
import { DailySetBlock } from "@/product/records/DailySetBlock";
import { noPickLoad } from "@/product/records/noPick";
import { ParlayRecordCard } from "@/product/records/ParlayRecordCard";
import { HomeHeader } from "./HomeHeader";
import { heroFacts, HomeHero } from "./HomeHero";
import { LiveTiles } from "./LiveTiles";
import { OfflineNote } from "./offline";
import { NewsBlock } from "./NewsBlock";
import { SuggestionCard } from "@/product/favorites/SuggestionCard";
import { ContextBlock, TodayBlock } from "./TodayBlocks";
import { TodayMatchesBlock } from "./TodayMatches";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { AtStakeBlock, RelevantNowBlock } from "./HomeStakes";
import { ResultsBlock } from "./ResultsBlock";
import { holdsLayers, LAYERS_HOLD_MS, layersOf, shownLayers, type HomeView } from "./layers";
import { wantsYesterday } from "./yesterday";
import { mineByRank } from "./related";
import { EditFavorites } from "./EditFavorites";
import { IdleTeamsNote } from "./IdleTeams";
import { ChoosePrompt, ForYouPart, Layer, LayersHold } from "./ParaTi";
import { useGuideScreen } from "@/product/guides/context";

type BoardQuery = UseQueryResult<Envelope<DailyBoard>>;
type HomeQuery = UseQueryResult<Envelope<Home>>;

function ParlayBlock({
  kind,
  board,
  active,
}: {
  kind: RecordKind;
  board: BoardQuery;
  /** The kind a phone has open (./KindSwitch): the other one waits, hidden, and shows from md up. */
  active: RecordKind;
}) {
  const Icon = PARLAY_ICON[kind];
  const data = board.data?.data;
  return (
    <section data-testid={`home-parlay-${kind}`} className={kindVisibility(kind, active)}>
      <SectionHeader
        title={parlayTitle(kind)}
        icon={<Icon aria-hidden className="h-4 w-4 shrink-0 text-gold" />}
        action={{ label: t("home.parlays.seeDetail"), to: "/parlays" }}
      />
      {data ? (
        <ParlayRecordCard
          kind={kind}
          parlay={kind === "daily" ? data.daily_parlay : data.multiday_parlay}
          evaluation={data.evaluation_mode}
          variant="compact"
          showTitle={false}
          className="mt-3"
        />
      ) : board.isError ? (
        <Card className="mt-3">
          <ErrorState error={board.error} onRetry={() => void board.refetch()} />
        </Card>
      ) : (
        <SkeletonBlock className="mt-3 h-72 rounded-xl" />
      )}
    </section>
  );
}

function built(p: ParlayRecord | null | undefined): boolean {
  return Boolean(p && p.legs.length > 0);
}

/**
 * PrediGol's two parlays, after the day's picks. Neither built: one honest line and the way to the Parlays page (each
 * card's own empty state is there), never two empty cards in the way of the day's matches.
 */
function HomeParlays({ board }: { board: BoardQuery }) {
  // «solo fútbol» or a pause (PM-14-07): PrediGol's parlays are bets, not shown
  const noPrices = useNoPrices();
  const data = board.data?.data;
  const [active, setActive] = useState<RecordKind>("daily");
  if (noPrices) return null;
  if (data && !built(data.daily_parlay) && !built(data.multiday_parlay)) {
    return (
      <p
        data-empty-state
        data-testid="home-parlays-none"
        className="flex items-start gap-2.5 rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground"
      >
        <Layers aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-gold" />
        <span className="min-w-0">
          {t("home.parlaysNone")}{" "}
          <Link
            to="/parlays"
            className="tap-y relative inline-flex items-center gap-0.5 whitespace-nowrap font-medium text-primary hover:underline"
          >
            {t("home.parlaysLink")}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </Link>
        </span>
      </p>
    );
  }
  return (
    <div className="grid grid-cols-1 items-start gap-9 sm:gap-10 @3xl:grid-cols-2 @3xl:gap-6">
      <KindSwitch active={active} onChange={setActive} className="-mb-5" />
      <ParlayBlock kind="daily" board={board} active={active} />
      <ParlayBlock kind="multiday" board={board} active={active} />
    </div>
  );
}

/** What is in play everywhere (GET /home), with its own loading and failure. */
function LiveNow({ query }: { query: HomeQuery }) {
  const home = query.data?.data;
  if (home) {
    return (
      <LiveTiles
        section={home.live}
        liveAt={home.data_freshness.live_at}
        elsewhere={(home.relevant?.data.length ?? 0) > 0}
      />
    );
  }
  return (
    <section data-testid="home-live">
      <SectionHeader
        title={t("home.live.title")}
        icon={<Radio aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        action={{ label: t("common.seeAll"), to: "/live" }}
      />
      {query.isError ? (
        <Card className="mt-3">
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        </Card>
      ) : (
        // As the live tiles lay out: a sliding row on a phone, a grid from the tablet up.
        <div
          aria-busy="true"
          aria-label={t("common.loading")}
          className="-mx-4 mt-3 flex gap-2.5 overflow-hidden px-4 sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-3 sm:px-0 @5xl:grid-cols-3"
        >
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <SkeletonBlock
              key={i}
              className={cn(
                "h-[5.5rem] w-[82%] max-w-[19rem] shrink-0 rounded-xl sm:w-auto sm:max-w-none",
                i >= 3 && "hidden sm:block",
              )}
            />
          ))}
        </div>
      )}
    </section>
  );
}

/**
 * Coming back to the app (a PWA from the background, a tab left open) reloads what Inicio shows once it is older than the
 * client's 15 s (plan Inicio, 1.4, F9): the router turns focus reloads off for the rest of the app, Inicio asks for them.
 */
const ON_RETURN = { refetchOnWindowFocus: true } as const;

/**
 * A column of Inicio at a desk; on a phone and a tablet its blocks are the page's own (`contents`), in the order each one
 * says. A container, so that a block lays its rows out by the column's room and not by the screen's.
 */
const COLUMN = "contents lg:@container lg:flex lg:min-w-0 lg:flex-col lg:gap-6 lg:*:order-none";

export function HomePage() {
  const preview = usePreviewParam();
  const { user } = useAuth();
  const reader = user?.role === "USER";
  // One Inicio for everyone (AP-I01, D1): behind FBI_HOME_UNIFIED, off → Inicio as it was.
  const { homeUnified: unified } = useUxFixSwitches();
  const home = useQuery({ ...live.home(preview), ...ON_RETURN });
  const today = useQuery({ ...live.today, ...ON_RETURN });
  const news = useQuery({ ...live.todayNews, ...ON_RETURN });
  const me = useQuery({ ...live.meToday, ...ON_RETURN, enabled: reader });
  const board = useQuery({ ...live.daily(preview), ...ON_RETURN });
  // Yesterday's set is asked for only while today's board says one of its picks is still open (plan Inicio, P4).
  const yesterday = useQuery({
    ...live.daily(preview, shiftDay(todayKey("America/Bogota"), -1)),
    ...ON_RETURN,
    enabled: wantsYesterday(board.data?.data),
  });
  const now = Date.now();
  // Yesterday's picks do not vanish at midnight while one of them is still to finish or settle.
  const openYesterday = (yesterday.data?.data?.set?.items ?? []).some(
    (i) => i.status === "PENDING",
  );
  // Two layers (closing plan 3.2): «Para ti» only once the reader chose something; PrediGol is the same for everyone. The
  // leagues and the team suggested until they choose are PrediGol's, labelled as suggested - never «tuyas».
  const layers = layersOf(me.data, today.data?.data);
  // «Partidos de hoy» and the forecasts of «Qué se juega» (maqueta 01, sheet I06): what GET /today already says.
  const todayMatches = today.data?.data?.matches.data ?? [];
  const forecasts = new Map(
    todayMatches.flatMap((m) => (m.forecast ? [[m.fixture_id, m.forecast] as const] : [])),
  );
  // At a desk the news are the side column's compact list; a phone and a tablet keep their cards.
  const desk = useMediaQuery("(min-width: 1024px)");
  // «Para ti / Todo» (plan maestro UX/UI 2026, PR-14). Where it opens is the reader's setting (decision 8): «Para ti» or
  // «Todo» as they chose in their profile and, until they choose, «Para ti» for a reader who follows something (the
  // selector only exists for them: without a layer of their own, Inicio is PrediGol's, as always).
  const [chosenView, setView] = useState<HomeView | null>(null);
  const view: HomeView = unified ? "all" : (chosenView ?? getDisplay().home_default ?? "mine");
  const shown = shownLayers(view, layers, unified);
  // A reader's layers go on top of PrediGol, so they are painted together with it, not after it (they would push it down), and
  // the day's picks and the board change height when they arrive: the page waits for /me/today, /today, /home and /daily - at
  // most LAYERS_HOLD_MS - and shows one block meanwhile. The owner is never held.
  const [holdExpired, setHoldExpired] = useState(false);
  const hold = holdsLayers({
    reader,
    mePending: me.isPending,
    todayPending: today.isPending,
    homePending: home.isPending,
    boardPending: board.isPending,
    expired: holdExpired,
  });
  useEffect(() => {
    if (!hold) return;
    const timer = window.setTimeout(() => setHoldExpired(true), LAYERS_HOLD_MS);
    return () => window.clearTimeout(timer);
  }, [hold]);
  // «El día en PrediGol»: counted from what the page already has (sheets I01, I03, I06)
  const hero = heroFacts(
    board.data?.data,
    today.data?.data ? (today.data.data.matches.data?.length ?? 0) : null,
    home.data?.data
      ? (home.data.data.live.data?.length ?? 0) + (home.data.data.relevant?.data?.length ?? 0)
      : null,
    today.data?.data ? forecasts.size : null,
  );
  // Sheet I03: a day without picks reads the matches once. "Lo más interesante de hoy" is chosen from the very matches of
  // "Qué se juega" (same sentence, same forecast), so on Inicio it shows only when that block has nothing to show; /picks keeps it.
  const highlights = !home.isPending && (home.data?.data?.at_stake?.data.length ?? 0) === 0;
  const teams = layers.mine && (today.data?.data?.following?.teams.length ?? 0) > 0;
  const common = { query: today, now } as const;
  // The general layer's news are the suggested matches' whatever the reader follows: with favourites they are a second
  // request (the first, «mine», feeds «Para ti»); without, the one request is already the general one.
  const general = useQuery({ ...live.todayNewsGeneral, ...ON_RETURN, enabled: layers.mine });
  // The screen's guide (plan UX-051) may launch once Inicio has what it draws.
  useGuideScreen("home", {
    ready: !home.isPending && !today.isPending && (!reader || !me.isPending),
  });
  if (hold) {
    return (
      <div className="space-y-9 sm:space-y-10" data-testid="home-page">
        <HomeHeader
          freshness={home.data?.data?.data_freshness ?? null}
          inPlay={(home.data?.data?.live?.data?.length ?? 0) > 0}
          admin={!reader}
          loading={home.isPending}
          name={user?.display_name}
        />
        <OfflineNote />
        <LayersHold />
      </div>
    );
  }
  return (
    <div className="space-y-9 sm:space-y-10" data-testid="home-page">
      <HomeHeader
        freshness={home.data?.data?.data_freshness ?? null}
        inPlay={(home.data?.data?.live?.data?.length ?? 0) > 0}
        admin={!reader}
        loading={home.isPending}
        name={user?.display_name}
        selector={
          shown.selector ? (
            <Segmented
              value={view}
              onChange={setView}
              label={t("home.view.label")}
              size="lg"
              testId="home-view"
              className="max-sm:order-last max-sm:w-full"
              full
              options={[
                { value: "mine", label: t("home.layers.forYou") },
                { value: "all", label: t("home.view.all") },
              ]}
            />
          ) : null
        }
      />
      <OfflineNote />
      {shown.forYou ? (
        <Layer
          id="for-you"
          title={t(unified ? "home.unified.title" : "home.layers.forYou")}
          hint={t(unified ? "home.unified.hint" : "home.layers.forYouHint")}
          tone="primary"
          action={<EditFavorites />}
        >
          {layers.mine ? (
            <TodayBlock {...common} suggestion={<SuggestionCard />} choose={false} />
          ) : null}
          {layers.mine ? <NewsBlock mine query={news} now={now} /> : null}
          <ForYouPart part="players" query={me} board={board} teams={teams} now={now} />
          {layers.mine ? <ContextBlock {...common} /> : null}
          <ForYouPart part="picks" query={me} board={board} teams={teams} now={now} />
          <ForYouPart part="notices" query={me} board={board} teams={teams} now={now} />
          <IdleTeamsNote reader={reader} />
        </Layer>
      ) : null}
      {shown.predigol ? (
        <Layer
          id="predigol"
          title={t("home.layers.predigol")}
          hint={unified ? undefined : t("home.layers.predigolHint")}
          tone="gold"
          quiet={unified}
        >
          {layers.prompt && reader ? <ChoosePrompt teams={unified} /> : null}
          {/* At a desk (sheet I06) the day reads in two columns: what PrediGol recommends and what is played on the
              left, the parlays, the news and the results in a side column of 380 px. On a phone and a tablet the blocks
              keep the one column and the order they always had (`order-*`; the columns are not boxes there). */}
          <div
            className="flex flex-col gap-9 sm:gap-10 lg:grid lg:grid-cols-[minmax(0,1fr)_23.75rem] lg:items-start lg:gap-6"
            data-testid="home-columns"
          >
            <div className={COLUMN} data-testid="home-main">
              {hero ? <HomeHero facts={hero} className="order-0" /> : null}
              {openYesterday ? (
                <div className="order-1 min-w-0">
                  <DailySetBlock
                    query={yesterday}
                    variant="home"
                    title={t("records.daily.yesterdayOpen")}
                  />
                </div>
              ) : null}
              <div className="order-2 min-w-0">
                <DailySetBlock
                  query={board}
                  variant="home"
                  noPick={noPickLoad(today, (d) => d.no_pick.data)}
                  highlights={highlights}
                  mine={layers.forYou ? mineByRank(me.data?.picks) : undefined}
                />
              </div>
              <div className="order-4 min-w-0 empty:hidden">
                <RelevantNowBlock query={home} />
              </div>
              <div className="order-5 min-w-0 empty:hidden">
                <AtStakeBlock query={home} now={now} forecasts={forecasts} />
              </div>
              <div className="order-7 min-w-0">
                <LiveNow query={home} />
              </div>
            </div>
            <aside className={COLUMN} data-testid="home-side" aria-label={t("home.sideLabel")}>
              <div className="order-3 min-w-0">
                <HomeParlays board={board} />
              </div>
              <div className="order-6 min-w-0 empty:hidden">
                <NewsBlock query={layers.mine ? general : news} now={now} compact={desk} />
              </div>
              <div className="order-7 min-w-0 empty:hidden">
                <TodayMatchesBlock matches={todayMatches} />
              </div>
              <div className="order-8 min-w-0">
                <ResultsBlock query={home} now={now} />
              </div>
            </aside>
          </div>
        </Layer>
      ) : (
        <p className="text-caption text-muted-foreground" data-testid="home-view-note">
          {t("home.view.mineNote")}
        </p>
      )}
    </div>
  );
}
