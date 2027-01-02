/**
 * What Inicio takes from the reader's own choice besides their matches and news (closing plan 3.2; plan UX, A13 and section 38; UX-506):
 * their players with the state of the next match of his team, the bells they rang and whether the line-ups can reach them - and,
 * while they chose nothing, the one line that asks for their teams. Their matches are ./TodayBlocks; which of the day's picks are
 * theirs is said on the pick's own card (./MineChips).
 *
 * Every part is a fact of the reader's favourites or of the data, never a number of PrediGol's. A part with nothing to tell stays out; a
 * failure shows with its reference and a retry, never as an empty list.
 */
import { Link } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import { Bell, Star, User, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Loading } from "@/components/system/Loading";
import { TeamLogo } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { formatKickoff, formatTime, getTimeZone, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { MeToday, PlayerState, WatchedPlayer } from "@/lib/api/v1/types_me_today";
import { positionLabel } from "@/product/shared/position";
import { useFold } from "./fold";
import { stateText } from "./playerState";
import { Card, ErrorState, SectionHeader, SkeletonBlock } from "@/product/shared/States";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

export type MeQuery = UseQueryResult<MeToday>;

/**
 * What a reader sees while the page waits to know its layers (./layers, `holdsLayers`): one block as tall as the screen, so
 * nothing - the footer included - sits below it to be pushed when the layers appear together.
 */
export function LayersHold() {
  return (
    <Loading
      data-testid="home-layers-hold"

      className="min-h-svh space-y-3"
    >
      <SkeletonBlock className="h-4 w-40" />
      <SkeletonBlock className="h-72 rounded-xl" />
    </Loading>
  );
}

/** Where a reader's «cerrar» of the line is kept (this browser only): it is a convenience, never state that matters. */
export const CHOOSE_CLOSED_KEY = "predigol.home.chooseClosed";

/**
 * Without favourites: one discreet line to choose them (plan de Inicio, 3.2) - the product is whole without them, so it can be
 * closed, and stays closed on this browser. It shows from the first paint and goes away once the reader's choice is read.
 */
export function ChoosePrompt() {
  const [closed, setClosed] = useState(false);
  useEffect(() => {
    try {
      if (window.localStorage.getItem(CHOOSE_CLOSED_KEY) === "1") setClosed(true);
    } catch {
      /* storage unavailable: the line shows */
    }
  }, []);
  if (closed) return null;
  const close = () => {
    setClosed(true);
    try {
      window.localStorage.setItem(CHOOSE_CLOSED_KEY, "1");
    } catch {
      /* storage unavailable: it closes for this visit only */
    }
  };
  return (
    <aside
      data-testid="choose-prompt"
      className="flex items-center gap-2.5 rounded-xl border border-dashed border-border-strong py-1 pl-3.5 pr-1"
    >
      <Star aria-hidden className="h-4 w-4 shrink-0 text-primary" />
      <p className="min-w-0 flex-1 py-2 text-sm leading-snug">{t("home.choose.body")}</p>
      <Link
        to="/profile"
        hash="football"
        data-testid="choose-prompt-link"
        className="relative inline-flex min-h-11 shrink-0 items-center rounded-md px-1.5 text-sm font-semibold text-primary hover:underline"
      >
        {t("home.choose.action")}
      </Link>
      <button
        type="button"
        onClick={close}
        data-testid="choose-prompt-close"
        aria-label={t("common.close")}
        className="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-elevated hover:text-foreground"
      >
        <X aria-hidden className="h-4 w-4" />
      </button>
    </aside>
  );
}

const TONE: Readonly<Record<PlayerState, string>> = {
  starter: "border-positive/40 bg-positive-soft text-positive",
  bench: "border-info/30 bg-info-soft text-info",
  left_out: "border-warning/40 bg-warning-soft text-warning",
  absent: "border-negative/40 bg-negative-soft text-negative",
  doubtful: "border-warning/40 bg-warning-soft text-warning",
  waiting: "border-border bg-elevated/60 text-muted-foreground",
  no_match: "border-border bg-elevated/60 text-muted-foreground",
};

function PlayerRow({ p, now }: { p: WatchedPlayer; now: number }) {
  const body = (
    <>
      <span aria-hidden className="mt-0.5 shrink-0">
        {p.team ? (
          <TeamLogo src={p.team.logo_url} name={p.team.name} size={28} />
        ) : (
          <User className="h-7 w-7 text-subtle-foreground" />
        )}
      </span>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="flex min-w-0 items-baseline gap-2">
          <span className="min-w-0 truncate text-sm font-medium">{p.name}</span>
          {p.position ? (
            <span className="shrink-0 text-caption text-muted-foreground">
              {ofWomen(positionLabel(p.position), womenSide(p.team?.name))}
            </span>
          ) : null}
        </p>
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption">
          <span
            data-testid="player-state"
            data-state={p.state}
            className={cn(
              "max-w-full truncate rounded-full border px-2 py-px font-medium",
              TONE[p.state],
            )}
          >
            {stateText(p)}
          </span>
          {p.next ? (
            <span className="min-w-0 break-words text-muted-foreground" data-testid="player-next">
              {t("home.players.next", {
                home: p.next.home.name,
                away: p.next.away.name,
                when: formatKickoff(p.next.kickoff_at, getTimeZone(), now),
              })}
            </span>
          ) : null}
        </div>
      </div>
    </>
  );
  const cls = "flex h-full items-start gap-3 px-4 py-3 max-[299px]:gap-2 max-[299px]:px-3 sm:px-5";
  return p.next ? (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(p.next.fixture_id) }}
      hash="lineups"
      data-testid="player-row"
      data-player={p.id}
      className={cn(
        cls,
        "transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
      )}
    >
      {body}
    </Link>
  ) : (
    <div data-testid="player-row" data-player={p.id} className={cls}>
      {body}
    </div>
  );
}

/** Tus jugadores: the players the reader follows, in the order they chose them, each with what his next match says. */
export function PlayersBlock({
  players,
  now,
  action = null,
}: {
  players: WatchedPlayer[];
  now: number;
  /** The way to change the favourites, when no block above has it. */
  action?: ReactNode;
}) {
  // A phone keeps three before «Ver más» (plan de Inicio, 4.1).
  const fold = useFold(players.length, 3);
  if (players.length === 0) return null;
  return (
    <section data-testid="home-players">
      <SectionHeader
        title={t("home.players.title")}
        icon={<User aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        aside={action}
      />
      <Card className="mt-3 overflow-hidden">
        <ul className="grid grid-cols-1 gap-px bg-border/70 @2xl:grid-cols-2">
          {players.map((p, i) => (
            <li key={p.id} className={cn("bg-card", fold.row(i))}>
              <PlayerRow p={p} now={now} />
            </li>
          ))}
          {players.length % 2 === 1 ? (
            <li aria-hidden className="hidden bg-card @2xl:block" />
          ) : null}
        </ul>
      </Card>
      {fold.more}
    </section>
  );
}

const BELLS_SHOWN = 3;

/** Tus avisos: the bells the reader rang for matches to come and whether what happens to their teams can reach them. */
export function NoticesBlock({
  me,
  teams,
  now,
}: {
  me: MeToday;
  /** The reader follows a team: most notices are about teams. */
  teams: boolean;
  now: number;
}) {
  const n = me.notices;
  if (!n) return null;
  const status =
    !n.available || !teams ? null : n.devices === 0 ? "noDevice" : n.teams ? "teamsOn" : "teamsOff";
  const bells = n.bells.slice(0, BELLS_SHOWN);
  if (bells.length === 0 && status === null) return null;
  return (
    <section data-testid="home-notices">
      <SectionHeader
        title={t("home.notices.title")}
        icon={<Bell aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
      />
      {bells.length > 0 ? (
        <Card className="mt-3 overflow-hidden">
          <ul className="divide-y divide-border/70" data-testid="notices-bells">
            {bells.map((b) => (
              <li key={b.fixture_id} className="bg-card">
                <Link
                  to="/matches/$fixtureId"
                  params={{ fixtureId: String(b.fixture_id) }}
                  data-testid="notices-bell"
                  className="flex items-start gap-3 px-4 py-3 text-sm transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
                >
                  <Bell aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground" />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words font-medium">
                      {b.home.name} – {b.away.name}
                    </span>
                    <span className="block text-caption text-muted-foreground">
                      {t("home.notices.bell", {
                        minutes: t(
                          b.minutes_before !== null
                            ? `push.bell.minutes.${b.minutes_before}`
                            : b.goals
                              ? "push.bell.goals"
                              : "push.profile.row.more.help",
                        ),
                        when:
                          relativeDay(b.kickoff_at, getTimeZone(), now) === null
                            ? formatKickoff(b.kickoff_at, getTimeZone(), now)
                            : formatTime(b.kickoff_at),
                      })}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
      {n.bells.length > BELLS_SHOWN ? (
        <p className="mt-2 text-caption text-subtle-foreground" data-testid="notices-more">
          {t("home.notices.more", { count: n.bells.length - BELLS_SHOWN })}
        </p>
      ) : null}
      {status ? (
        <p
          className="mt-2 text-caption text-muted-foreground"
          data-testid="notices-status"
          data-status={status}
        >
          {t(`home.notices.${status}`)}{" "}
          {status !== "teamsOn" ? (
            <Link
              to="/profile"
              hash="notifications"
              data-testid="notices-link"
              className="tap-y relative inline-flex items-center font-medium text-primary hover:underline"
            >
              {t(status === "noDevice" ? "home.notices.enable" : "home.notices.manage")}
            </Link>
          ) : null}
        </p>
      ) : null}
    </section>
  );
}

/** GET /me/today could not be read: its reference and a retry, once - never an empty list standing for a failure. */
export function MineFailed({ query }: { query: MeQuery }) {
  if (!query.isError || query.data) return null;
  return (
    <Card data-testid="for-you-failed">
      <ErrorState error={query.error} onRetry={() => void query.refetch()} />
    </Card>
  );
}
