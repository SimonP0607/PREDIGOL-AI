/**
 * «Jugadores» beside «Equipos» (módulo Jugadores, fase 3; lámina J01; UX-339): the pure part. The leaders mix two sources, each
 * shown as it is: the provider's own lists (goals, assists, cards: a season total, never a rate) and PrediGol's lists from the match
 * sheets (BE-127: shots, shots on target, key passes, dribbles in total and per 90, and the provider's mean rating). A rate per 90
 * of a provider list would be ranked from its top 20 only, so «Por 90 minutos» offers only the lists BE-127 ranks itself.
 */
import type { CompetitionSummary } from "@/lib/api/v1/types";
import type { Leader, LeaderList, LeaderListName, PlayerSummary } from "@/lib/api/v1/types_center";
import type { ComputedLeaderList, LeaderMetric } from "@/lib/api/v1/types_playerleaders";
import { positionKey, type PositionKey } from "@/product/teams/playerTabs";

export type HubMode = "total" | "per90";

/** The kinds of J01, in its order. */
export const LEADER_KINDS = [
  "goals",
  "shots_on_target",
  "assists",
  "shots_total",
  "passes_key",
  "dribbles_success",
  "rating",
  "cards",
] as const;
export type LeaderKind = (typeof LEADER_KINDS)[number];

const PROVIDER: Partial<Record<LeaderKind, LeaderListName>> = {
  goals: "topscorers",
  assists: "topassists",
  cards: "topyellowcards",
};

/** Whether a kind is one of the provider's lists (a season total only). */
export function isProviderKind(kind: LeaderKind): boolean {
  return PROVIDER[kind] !== undefined;
}

export interface HubEntry {
  rank: number;
  playerId: number | null;
  name: string;
  team: string | null;
  value: number;
  /** Minutes behind the figure; null when the source does not tell. */
  minutes: number | null;
  /** The provider's photo (decision of the owner of 21-dic); null: initials. */
  photo: string | null;
}

export interface HubList {
  kind: LeaderKind;
  /** «total», «per90» or, for the rating, «mean». */
  mode: "total" | "per90" | "mean";
  /** The minutes a player needs to enter (0 for a total). */
  minMinutes: number;
  entries: HubEntry[];
}

function providerValue(kind: LeaderKind, r: Leader): number | null {
  if (kind === "goals") return r.goals;
  if (kind === "assists") return r.assists;
  return r.yellow_cards;
}

function fromProvider(kind: LeaderKind, list: LeaderList | undefined): HubList | null {
  if (!list) return null;
  const entries: HubEntry[] = [];
  for (const r of list.rows) {
    const value = providerValue(kind, r);
    if (value === null) continue;
    entries.push({
      rank: r.rank,
      playerId: r.player_id,
      name: r.name ?? "—",
      team: r.team,
      value,
      minutes: r.minutes,
      photo: r.photo_url,
    });
  }
  return entries.length ? { kind, mode: "total", minMinutes: 0, entries } : null;
}

function fromComputed(
  kind: LeaderKind,
  mode: HubMode,
  lists: readonly ComputedLeaderList[],
): HubList | null {
  const metric = kind as LeaderMetric;
  const want = metric === "rating" ? "mean" : mode;
  const list = lists.find((l) => l.metric === metric && l.mode === want);
  if (!list || list.entries.length === 0) return null;
  return {
    kind,
    mode: list.mode,
    minMinutes: list.min_minutes,
    entries: list.entries.map((e) => ({
      rank: e.rank,
      playerId: e.player_id,
      name: e.player_name,
      team: e.team?.name ?? null,
      value: e.value,
      minutes: e.minutes_with_data,
      photo: null,
    })),
  };
}

/**
 * The lists the reader can choose, in J01's order: in «Total» every list that has rows; in «Por 90 minutos» only PrediGol's own
 * (and the mean rating, which is the same in both). A list with no row is left out, never drawn empty.
 */
export function hubLists(
  mode: HubMode,
  provider: readonly LeaderList[],
  computed: readonly ComputedLeaderList[],
): HubList[] {
  const out: HubList[] = [];
  for (const kind of LEADER_KINDS) {
    const name = PROVIDER[kind];
    if (name !== undefined) {
      if (mode === "per90") continue;
      const list = fromProvider(
        kind,
        provider.find((l) => l.kind === name),
      );
      if (list) out.push(list);
    } else {
      const list = fromComputed(kind, mode, computed);
      if (list) out.push(list);
    }
  }
  return out;
}

/**
 * The competitions offered, most followed first: the ones PrediGol tracks with a season, by tier (1 first, unknown last), then by
 * how many matches they hold, then by name.
 */
export function hubCompetitions(all: readonly CompetitionSummary[]): CompetitionSummary[] {
  return all
    .filter((c) => c.current_season !== null && c.fixtures > 0)
    .sort(
      (a, b) =>
        Number(b.is_tracked) - Number(a.is_tracked) ||
        (a.tier ?? 99) - (b.tier ?? 99) ||
        b.fixtures - a.fixtures ||
        a.name.localeCompare(b.name),
    );
}

export interface PlayerFilters {
  position: PositionKey | "all";
  /** The provider's English nationality, as sent; "all" for every one. */
  nationality: string;
}

/** The players a list keeps under the position and nationality chosen. */
export function filterPlayers(
  players: readonly PlayerSummary[],
  f: PlayerFilters,
): PlayerSummary[] {
  return players.filter(
    (p) =>
      (f.position === "all" || positionKey(p.position) === f.position) &&
      (f.nationality === "all" || p.nationality === f.nationality),
  );
}

/** The nationalities present in a list, each once, sorted by the label the reader reads. */
export function nationalities(
  players: readonly PlayerSummary[],
  label: (english: string) => string,
): { value: string; label: string }[] {
  const seen = new Set<string>();
  for (const p of players) if (p.nationality) seen.add(p.nationality);
  return [...seen]
    .map((value) => ({ value, label: label(value) }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

export type SquadSort = "apps" | "minutes" | "goals" | "assists" | "rating";

function ratingNumber(p: PlayerSummary): number | null {
  if (p.avg_rating === null || p.avg_rating === undefined) return null;
  const n = Number(p.avg_rating);
  return Number.isFinite(n) && n > 0 ? n : null;
}

/** A sortable column's figure; null when the API does not tell (sorted last, never read as 0). */
export function squadFigure(p: PlayerSummary, col: SquadSort): number | null {
  if (col === "apps") return p.apps;
  if (col === "minutes") return p.minutes;
  if (col === "goals") return p.goals;
  if (col === "assists") return p.assists;
  return ratingNumber(p);
}

/** A team's players sorted by a column, highest first; a figure the API does not tell goes last; ties by name. */
export function sortSquad(players: readonly PlayerSummary[], col: SquadSort): PlayerSummary[] {
  return [...players].sort((a, b) => {
    const x = squadFigure(a, col);
    const y = squadFigure(b, col);
    if (x === null && y === null) return a.name.localeCompare(b.name);
    if (x === null) return 1;
    if (y === null) return -1;
    return y - x || a.name.localeCompare(b.name);
  });
}

/** How a figure reads: a total as a whole number, a rate per 90 with two decimals, a mean rating with one or two. */
export function formatValue(value: number, mode: HubList["mode"], locale: string): string {
  const digits = mode === "total" ? 0 : 2;
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: mode === "total" ? 0 : mode === "mean" ? 1 : 2,
    maximumFractionDigits: digits,
  }).format(value);
}
