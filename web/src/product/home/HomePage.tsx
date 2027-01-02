/**
 * Inicio (plan UX, A9 and A10; section 24; closing plan 3.2; UX-506): «qué hay hoy para mí» in five seconds. One page for everyone, where each
 * thing is said once and what is the reader's goes before the rest. On a phone and a tablet, top to bottom:
 *
 *   1  El día en PrediGol       the day's picks, with their cards under it; without any, the day's match with its forecast, and in one line
 *                               that there are none and why (UX-618)
 *      Primeros pasos           in the free days of a new account: one thing at a time, until they are done (UX-640)
 *   2  Tus partidos             only once the reader follows a league or a team: today's, live first, or what comes next; without
 *                               favourites, one line that asks for their teams (it can be closed)
 *   3  Tus jugadores            the ones they follow: starter, bench, left out, missing or doubtful
 *   4  Parlay del día           PrediGol's parlay, compact, on the days there is one (láminas I01/I06/I07)
 *   5  En vivo ahora            what is in play: the matches with a reason to look at them first (a final, a second leg, a fight for the
 *                               title / Europe / relegation / promotion, a comeback), then the others
 *   6  Próximos partidos        the next 36 hours: the matches with something at stake and the leagues most followed in Colombia
 *      Rachas                   one line: a team that plays today and what it has been repeating (UX-522)
 *      El reto del día          one line: today's hidden player, or how it went (UX-526)
 *   7  Noticias                 the reader's first, then the ones that matter most (one labelled rumour at most)
 *   8  Tus avisos               the bells they rang, and whether the line-ups can reach them
 *   9  Últimos resultados       the last 24 hours
 *
 * At a desk they are two columns: 1, 2, 5, 6, Rachas and the challenge on the left; the parlay, the players, the news, the notices and the results in a
 * side column of 380 px (sheet I06). A match shown in «Tus partidos» is not said again by 5 or 6. A block with nothing to show stays
 * out of the page; a failure never reads as an empty list, and each block loads, fails and retries on its own. A reader's page is
 * painted at once: until /me/today, /today, /home and /daily answer (at most 1.5 s) it shows one block, so nothing pushes down what is
 * already painted. Nothing here calls the AI.
 */
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ALONGSIDE, tellsItsHeight } from "@/lib/alongside";
import { t } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import { onDemand } from "@/lib/onDemand";
import { getTimeZone, shiftDay, todayKey } from "@/lib/time";
import { useAuth, useNoPrices, usePreviewParam } from "@/lib/auth/AuthProvider";
import type { Envelope } from "@/lib/api/v1/types";
import type { DailyBoard, ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { LoadingBlock, SectionHeader } from "@/product/shared/States";
import { PARLAY_ICON, parlayTitle } from "@/product/parlays/parlayText";
import { DailySetBlock } from "@/product/records/DailySetBlock";
import { ParlayOfDayCompact } from "@/product/picks/ParlayOfDayCompact";
import { SuggestionCard } from "@/product/favorites/SuggestionCard";
import { useGuideScreen } from "@/product/guides/context";
import { useNow } from "@/product/live/useNow";
import { HomeHeader } from "./HomeHeader";
import { dayMatch } from "./dayMatch";
import { DayMatchHero } from "./DayMatchHero";
import { heroFacts, HomeHero } from "./HomeHero";
import { linesOf } from "./HomeStakes";
import { inPlayNow, LiveBlock } from "./LiveBlock";
import { MoreToday } from "./MoreToday";
import { OfflineNote } from "./offline";
import { NewsBlock } from "./NewsBlock";
import { TodayBlock } from "./TodayBlocks";
import { idsOf, myMatches, played } from "./today";
import { UpcomingBlock } from "./UpcomingBlock";
import { upcoming } from "./upcoming";
import { ResultsBlock } from "./ResultsBlock";
import { holdsLayers, LAYERS_HOLD_MS, layersOf } from "./layers";
import { wantsYesterday } from "./yesterday";
import { mineByRank } from "./related";
import { EditFavorites } from "./EditFavorites";
import { inFreeDays, keptSteps, noticesHere, stepsOf } from "./newcomer";
import { IdleTeamsNote } from "./IdleTeams";
import { ChoosePrompt, LayersHold, MineFailed, NoticesBlock, PlayersBlock } from "./ParaTi";

// only an account in its free days has first steps, and only until they are done: nobody else downloads them
const FirstSteps = onDemand(
  () => import("./FirstSteps").then((m) => m.FirstSteps),
  <LoadingBlock className="h-56 rounded-feature" />,
);

type BoardQuery = UseQueryResult<Envelope<DailyBoard>>;

const NONE: ReadonlySet<number> = new Set();

function built(p: ParlayRecord | null | undefined): boolean {
  return Boolean(p && p.legs.length > 0);
}

/**
 * PrediGol's parlay (láminas I01/I06/I07): the day's, as the compact card - its picks with their prices, the combined price, the way to
 * Parlays -; the multi-day one when it is the only one built. With none built, or while they are not known, nothing: a day
 * without them is told once, by «El día en PrediGol», and what a parlay is lives in Parlays.
 */
function HomeParlay({ board }: { board: BoardQuery }) {
  // «solo fútbol» or a pause (PM-14-07): PrediGol's parlays are bets, not shown
  const noPrices = useNoPrices();
  const data = board.data?.data;
  if (noPrices || !data) return null;
  const kind: RecordKind = built(data.daily_parlay) ? "daily" : "multiday";
  const parlay = kind === "daily" ? data.daily_parlay : data.multiday_parlay;
  if (!parlay || !built(parlay)) return null;
  const Icon = PARLAY_ICON[kind];
  return (
    <section data-testid={`home-parlay-${kind}`}>
      <SectionHeader
        title={parlayTitle(kind)}
        icon={<Icon aria-hidden className="h-4 w-4 shrink-0 text-gold" />}
      />
      <div className="mt-3">
        <ParlayOfDayCompact parlay={parlay} evaluation={data.evaluation_mode} />
      </div>
    </section>
  );
}

function ForecastNote() {
  return (
    <p className="text-caption text-subtle-foreground" data-testid="forecast-note">
      {t("home.forecastNote")}
    </p>
  );
}

/**
 * Coming back to the app (a PWA from the background, a tab left open) reloads what Inicio shows once it is older than the
 * client's 15 s (plan Inicio, 1.4, F9): the router turns focus reloads off for the rest of the app, Inicio asks for them.
 */
const ON_RETURN = { refetchOnWindowFocus: true } as const;

const MINUTE_MS = 60_000;

/**
 * A column of Inicio at a desk; on a phone and a tablet its blocks are the page's own (`contents`), in the order each one
 * says. A container, so that a block lays its rows out by the column's room and not by the screen's. The shorter of the two goes along.
 */
const COLUMN = `contents lg:@container lg:flex lg:min-w-0 lg:flex-col lg:gap-8 lg:*:order-none ${ALONGSIDE}`;

export function HomePage() {
  const preview = usePreviewParam();
  const noPrices = useNoPrices();
  const { user } = useAuth();
  const reader = user?.role === "USER";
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
  // «en 25 min» counts down while the page is open, whether or not an answer changes: it is drawn again every minute
  useNow(MINUTE_MS);
  const now = Date.now();
  // Yesterday's picks do not vanish at midnight while one of them is still to finish or settle.
  const openYesterday = (yesterday.data?.data?.set?.items ?? []).some(
    (i) => i.status === "PENDING",
  );
  const day = today.data?.data;
  const layers = layersOf(me.data, day);
  // The general news are the suggested matches' whatever the reader follows: with favourites they are a second request (the first is the
  // reader's own); without, the one request is already the general one.
  const general = useQuery({ ...live.todayNewsGeneral, ...ON_RETURN, enabled: layers.mine });
  const atStake = home.data?.data?.at_stake?.data ?? [];
  const hero = heroFacts(board.data?.data, day?.no_pick.data);
  // a day without picks opens with a match (UX-618), also in «solo fútbol», which knows of none; the owner's evaluation keeps its card
  const bare = noPrices || (hero !== null && hero.state !== "picks" && !hero.evaluation);
  const opening = bare ? dayMatch(atStake, day, getTimeZone(), now) : null;
  const said = opening?.match.fixture_id ?? null;
  const mine = layers.mine && day ? myMatches(day, getTimeZone(), now, said) : null;
  const shown = mine ? idsOf(mine) : NONE;
  const next = upcoming(atStake, day, said === null ? shown : new Set([...shown, said]), now);
  // why a match in play is worth a look: a row of «Tus partidos» says it, as it is left out of «En vivo ahora»
  const lines = new Map(
    (home.data?.data?.relevant?.data ?? []).flatMap((x) => {
      const line = linesOf(x.reasons)[0];
      return line ? [[x.match.fixture_id, line] as const] : [];
    }),
  );
  // A reader's own blocks go near the top, so they are painted together with the rest, not after it (they would push it down): the page
  // waits for /me/today, /today, /home and /daily - at most LAYERS_HOLD_MS - and shows one block meanwhile. The owner is never held.
  const [holdExpired, setHoldExpired] = useState(false);
  // they are looking for their team in the sheet of «Primeros pasos»: the step stays until they close it
  const [choosing, setChoosing] = useState(false);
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
  // The screen's guide (plan UX-051) may launch once Inicio has what it draws.
  useGuideScreen("home", {
    ready: !home.isPending && !today.isPending && (!reader || !me.isPending),
  });
  const header = (
    <HomeHeader
      freshness={home.data?.data?.data_freshness ?? null}
      inPlay={Boolean(home.data?.data && inPlayNow(home.data.data, NONE).length > 0)}
      admin={!reader}
      loading={home.isPending}
      name={user?.display_name}
    />
  );
  if (hold) {
    return (
      <div className="space-y-6 sm:space-y-8" data-testid="home-page">
        {header}
        <OfflineNote />
        <LayersHold />
      </div>
    );
  }
  // a day without picks is told by /today and its match chosen with /home: until both answer, or fail, there is nothing to say yet
  const heroWaits = (!noPrices && board.isPending) || (bare && (today.isPending || home.isPending));
  // while the day's matches are not known - still being read, or not read at all - it is said where they would be: in «Tus partidos» for a
  // reader who follows something, in «Próximos partidos» for the rest
  const onlyOpening = said !== null && mine !== null && mine.today.length + mine.next.length === 0;
  const showMine = (layers.mine && !onlyOpening) || (layers.forYou && !day);
  // «Primeros pasos»: their team, its goals on this device, a match from the inside - theirs, if one plays - and the score pool
  const teams =
    day?.following && !day.following.suggested ? day.following.teams.map((x) => x.name) : [];
  const proposed =
    mine?.today.find((m) => !played(m, now)) ??
    mine?.next[0] ??
    next[0]?.match ??
    opening?.match ??
    null;
  const step =
    reader && day !== undefined && inFreeDays(user?.membership)
      ? stepsOf({
          team: teams.length > 0 && !choosing,
          notices: noticesHere(),
          match: proposed !== null,
          kept: keptSteps(),
        }).now
      : null;
  // what a forecast is, once on the page: under the last list that has one («solo fútbol» or a pause: it speaks of picks)
  const noteIn = noPrices
    ? null
    : next.some((x) => x.match.forecast)
      ? "next"
      : mine?.today.some((m) => m.forecast)
        ? "mine"
        : opening
          ? "opening"
          : null;
  return (
    <div className="space-y-6 sm:space-y-8" data-testid="home-page">
      {header}
      <OfflineNote />
      {/* on a phone and a tablet the blocks lay their rows out by the page's room (`@container`), at a desk by their column's */}
      <div className="@container" data-testid="home-columns">
        <div className="flex flex-col gap-8 sm:gap-10 lg:grid lg:grid-cols-[minmax(0,1fr)_23.75rem] lg:items-start lg:gap-8">
          <div ref={tellsItsHeight} className={COLUMN} data-testid="home-main">
            <div className="order-1 min-w-0 space-y-4 empty:hidden">
              {heroWaits ? (
                <LoadingBlock className="h-96 rounded-feature @2xl:h-72" />
              ) : opening ? (
                <DayMatchHero of={opening} noPick={day?.no_pick.data ?? null} />
              ) : hero && !noPrices ? (
                <HomeHero facts={hero} />
              ) : null}
              {noteIn === "opening" ? <ForecastNote /> : null}
              <DailySetBlock
                query={board}
                variant="home"
                mine={layers.forYou ? mineByRank(me.data?.picks) : undefined}
              />
              {openYesterday ? (
                <DailySetBlock
                  query={yesterday}
                  variant="home"
                  title={t("records.daily.yesterdayOpen")}
                />
              ) : null}
            </div>
            <div className="order-2 min-w-0 space-y-3 empty:hidden">
              {showMine ? (
                <TodayBlock
                  query={today}
                  mine={mine}
                  now={now}
                  lines={lines}
                  action={<EditFavorites />}
                  suggestion={<SuggestionCard />}
                />
              ) : null}
              {noteIn === "mine" ? <ForecastNote /> : null}
              {/* not while the first steps ask for the same */}
              {layers.prompt && reader && step !== "team" ? <ChoosePrompt /> : null}
              {reader ? <MineFailed query={me} /> : null}
              {layers.forYou ? <IdleTeamsNote reader={reader} /> : null}
            </div>
            <MoreToday className="order-2 min-w-0" />
            <div className="order-5 min-w-0 empty:hidden">
              <LiveBlock query={home} hide={shown} />
            </div>
            <div className="order-6 min-w-0 space-y-3 empty:hidden">
              <UpcomingBlock rows={next} now={now} query={showMine ? null : today} />
              {noteIn === "next" ? <ForecastNote /> : null}
            </div>
          </div>
          <aside
            ref={tellsItsHeight}
            className={COLUMN}
            data-testid="home-side"
            aria-label={t("home.sideLabel")}
          >
            {step ? (
              <div className="order-1 min-w-0 empty:hidden">
                <FirstSteps
                  teams={teams}
                  match={proposed}
                  choosing={choosing}
                  onChoosing={setChoosing}
                />
              </div>
            ) : null}
            <div className="order-4 min-w-0 empty:hidden">
              <HomeParlay board={board} />
            </div>
            <div className="order-3 min-w-0 empty:hidden">
              {me.data ? (
                <PlayersBlock
                  players={me.data.players}
                  now={now}
                  action={layers.mine ? null : <EditFavorites />}
                />
              ) : null}
            </div>
            <div className="order-7 min-w-0 empty:hidden">
              <NewsBlock
                mine={layers.mine ? news : null}
                general={layers.mine ? general : news}
                now={now}
              />
            </div>
            <div className="order-8 min-w-0 empty:hidden">
              {me.data ? (
                <NoticesBlock
                  me={me.data}
                  teams={layers.mine && (day?.following?.teams.length ?? 0) > 0}
                  now={now}
                />
              ) : null}
            </div>
            <div className="order-9 min-w-0">
              <ResultsBlock query={home} now={now} hide={shown} />
            </div>
          </aside>
        </div>
      </div>
    </div>
  );
}
