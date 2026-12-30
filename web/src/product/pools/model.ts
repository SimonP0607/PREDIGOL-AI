/** What «La polla» (UX-563) reads from its answers: pure, for its pages, Inicio's line and the tests. */
import { LiveApiError } from "@/lib/api/v1/client";
import type { RoundName } from "@/lib/api/v1/types";
import type {
  PoolGame,
  PoolHead,
  PoolInvite,
  PoolMatch,
  PoolRow,
  PoolScore,
  PoolSheet,
} from "@/lib/api/v1/types_pools";
import { getLocale } from "@/lib/i18n";
import { formatDate, formatTime, getTimeZone, isFar, relativeDay } from "@/lib/time";
import { ordinal } from "@/product/shared/ordinal";
import { matchRound, stageLabel } from "@/product/shared/rounds";
import { t } from "./text";

/** The parts of a group, as its address says them. */
export const POOL_TABS = ["marcadores", "tabla", "grupo"] as const;
export type PoolTab = (typeof POOL_TABS)[number];

/** The most goals of one side anybody may say (`fbi.statmath.score_game.MOST_GOALS`). */
export const MOST_GOALS = 20;

export const invitePath = (code: string): string => `/polla/i/${code}`;

/** PrediGol's own is called in the reader's language; the others, as whoever made them wrote it. */
export function poolName(p: Pick<PoolHead, "name" | "official">): string {
  return p.official ? t("pools.official") : p.name;
}

type Followed = Pick<PoolHead, "competition" | "tournament" | "round" | "round_name">;

/**
 * A round as this group says it: «Fecha 4», without the tournament it already says it follows («Apertura - 4»), nor the competition.
 */
export function roundName(
  r: { round: string | null; round_name?: RoundName | null },
  p: Pick<PoolHead, "competition" | "tournament">,
): string {
  const own = p.tournament ? `${p.tournament} - ` : null;
  const label = own && r.round?.startsWith(own) ? r.round.slice(own.length) : r.round;
  const said = matchRound(
    {
      round: label && /^\d+$/.test(label) ? `Regular Season - ${label}` : label,
      round_name: r.round_name ?? null,
    },
    p.competition.name,
  );
  return said || p.competition.name;
}

/** The same inside a sentence: «Tu fecha 4». */
export const inside = (words: string): string => words.charAt(0).toLowerCase() + words.slice(1);

/** What a group follows: «Liga BetPlay · Apertura», «Premier League · Solo fecha 19». */
export function followed(p: Followed): string {
  return [
    p.competition.name,
    p.tournament ? stageLabel(p.tournament) : null,
    p.round ? t("pools.until.round", { round: inside(roundName(p, p)) }) : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

/** «hoy a las 6:10 pm», «mañana a la 1:00 pm», «el sáb 6 feb a las 4:00 pm»; over a week ahead, «el sáb 6 feb» (UX-582). */
export function whenCloses(iso: string, now: number = Date.now()): string {
  const day = relativeDay(iso, getTimeZone(), now);
  const english = getLocale() === "en";
  const on = english
    ? (day ?? `on ${formatDate(iso)}`)
    : day === "today"
      ? "hoy"
      : day === "tomorrow"
        ? "mañana"
        : `el ${formatDate(iso)}`;
  if (isFar(iso, now)) return on;
  const time = formatTime(iso);
  return english ? `${on} at ${time}` : `${on} a ${/^0?1:|^13:/.test(time) ? "la" : "las"} ${time}`;
}

/** «2 – 1», with the spaces a score has in a line. */
export const scoreText = (s: PoolScore): string => `${s.home}\u2009\u2013\u2009${s.away}`;

/** One goal more or less of a side. The first touch of a match says both: the other side starts at nought. */
export function stepped(said: PoolScore | null, side: "home" | "away", by: 1 | -1): PoolScore {
  const from = said ?? { home: 0, away: 0 };
  const next = said === null && by === -1 ? 0 : from[side] + by;
  return { ...from, [side]: Math.min(MOST_GOALS, Math.max(0, next)) };
}

/** A round with one score said: as the server will answer it, so nothing waits for it. */
export function withScore(sheet: PoolSheet, fixtureId: number, said: PoolScore): PoolSheet {
  const match = sheet.matches.find((m) => m.fixture_id === fixtureId);
  if (!match) return sheet;
  const first = match.said === null;
  return {
    ...sheet,
    matches: sheet.matches.map((m) => (m.fixture_id === fixtureId ? { ...m, said } : m)),
    rounds: sheet.rounds.map((r) =>
      first && r.round === sheet.round ? { ...r, missing: Math.max(0, r.missing - 1) } : r,
    ),
  };
}

/** What a match says at the end of its card. */
export function cornerOf(m: PoolMatch): { key: string; tone: "ok" | "asks" | "quiet" } {
  switch (m.state) {
    case "ahead":
      return m.said
        ? { key: "pools.score.saved", tone: "ok" }
        : { key: "pools.score.missing", tone: "asks" };
    case "live":
      return { key: "pools.score.live", tone: "ok" };
    case "finished":
      return { key: "pools.score.finished", tone: "quiet" };
    default:
      return { key: `pools.score.${m.state}`, tone: "quiet" };
  }
}

export const rowName = (r: Pick<PoolRow, "name" | "me" | "predigol">): string =>
  r.predigol ? "PrediGol" : r.me ? t("pools.me") : r.name;

/** What goes to a chat: the reader's own place and nobody else's name. */
export function shareText(pool: PoolHead, place: number, players: number): string {
  return t(pool.state === "open" ? "pools.share.text" : "pools.share.ended", {
    place: ordinal(place),
    count: players,
    name: poolName(pool),
    competition: pool.competition.name,
  });
}

/** What an invitation says to WhatsApp, before its link. */
export function inviteText(pool: PoolHead): string {
  return t("pools.group.message", { name: poolName(pool), competition: pool.competition.name });
}

/** The three results of a match by how many said them; null when nobody did. */
export function splitOf(
  game: Pick<PoolGame, "split" | "match">,
): { key: "home" | "draw" | "away"; label: string; count: number }[] | null {
  const { home, draw, away } = game.split;
  if (home + draw + away === 0) return null;
  return [
    { key: "home" as const, label: game.match.home.name, count: home },
    { key: "draw" as const, label: t("pools.game.draw"), count: draw },
    { key: "away" as const, label: game.match.away.name, count: away },
  ].filter((x) => x.count > 0);
}

/** Why nobody else enters by a link now; null when they may. */
export function shut(i: Pick<PoolInvite, "state" | "full">): string | null {
  if (i.state !== "open") return t("pools.invited.over");
  return i.full ? t("pools.invited.full") : null;
}

const SAID = new Set([
  "invalid_name",
  "name_goes_elsewhere",
  "name_of_the_house",
  "nothing_to_play",
  "too_many_made",
  "too_many_in",
  "pool_full",
  "pool_over",
  "put_out",
  "match_started",
]);

/** What went wrong, in the reader's words. */
export function problem(error: unknown): string {
  const code = error instanceof LiveApiError ? error.code : "";
  return t(`pools.errors.${SAID.has(code) ? code : "failed"}`);
}

export const isCode = (error: unknown, code: string): boolean =>
  error instanceof LiveApiError && error.code === code;
