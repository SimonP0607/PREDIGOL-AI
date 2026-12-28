/**
 * «Jugadores» beside «Equipos» (módulo Jugadores, fase 3; lámina J01, approved by the owner on 18-dic-2026; UX-339, UX-373): the pure
 * part. The leaders and the table «Explorar» are the season's sums of PrediGol's match sheets (BE-127), with the goals, assists and
 * yellow cards the competition's page counts over every match (IA-503); a league without player statistics of enough of its matches has
 * only those three lists: its first 20, a total and never a rate.
 */
import type { CompetitionSummary } from "@/lib/api/v1/types";
import type { Leader, LeaderList, LeaderListName, PlayerSummary } from "@/lib/api/v1/types_center";
import type { ComputedLeaderList } from "@/lib/api/v1/types_playerleaders";
import type {
  PlayerHighlight,
  SeasonPlayerRow,
  SeasonSort,
} from "@/lib/api/v1/types_seasonplayers";
import { REGIONS, regionOf, type Region } from "@/product/competitions/region";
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
  "yellow_cards",
] as const;
export type LeaderKind = (typeof LEADER_KINDS)[number];

/** The lists J01 draws open side by side: two on a tablet, four on a desktop; the rest wait under «Más listas». */
export const OPEN_KINDS: Record<"tablet" | "desktop", readonly LeaderKind[]> = {
  tablet: ["goals", "shots_on_target"],
  desktop: ["goals", "shots_on_target", "assists", "passes_key"],
};

/**
 * The lists that open side by side and the ones that wait. J01's own go first and, where a league does not have one of them, the next it
 * has takes its place: a league with goals and yellow cards alone shows both, not one of them across the whole page (UX-390).
 */
export function openLists(
  lists: readonly HubList[],
  drawn: readonly LeaderKind[],
): [HubList[], HubList[]] {
  const first = lists.filter((l) => drawn.includes(l.kind));
  const next = lists.filter((l) => !drawn.includes(l.kind));
  const fill = drawn.length - first.length;
  return [[...first, ...next.slice(0, fill)], next.slice(fill)];
}

export interface HubEntry {
  rank: number;
  playerId: number | null;
  name: string;
  team: string | null;
  value: number;
  /** The total behind a rate per 90; null when the figure is not a rate. */
  total: number | null;
  /** Minutes behind the figure; null when the source does not tell. */
  minutes: number | null;
  /** The provider's photo (decision of the owner of 21-dic); null: initials. */
  photo: string | null;
}

export interface HubList {
  kind: LeaderKind;
  /** «total», «per90» or, for the rating, «mean». */
  mode: "total" | "per90" | "mean";
  entries: HubEntry[];
}

/**
 * The lists the reader can choose, in J01's order: the counts in the mode chosen and the mean rating, which is the same in both. A
 * list with no row is left out, never drawn empty.
 */
export function hubLists(mode: HubMode, computed: readonly ComputedLeaderList[]): HubList[] {
  const out: HubList[] = [];
  for (const kind of LEADER_KINDS) {
    const want = kind === "rating" ? "mean" : mode;
    const list = computed.find((l) => l.metric === kind && l.mode === want);
    if (!list || list.entries.length === 0) continue;
    out.push({
      kind,
      mode: list.mode,
      entries: list.entries.map((e) => ({
        rank: e.rank,
        playerId: e.player_id,
        name: e.player_name,
        team: e.team?.name ?? null,
        value: e.value,
        total: list.mode === "per90" ? (e.total ?? null) : null,
        minutes: e.minutes_with_data,
        photo: e.photo_url ?? null,
      })),
    });
  }
  return out;
}

const COUNTED: ReadonlyArray<readonly [LeaderKind, LeaderListName, (r: Leader) => number | null]> =
  [
    ["goals", "topscorers", (r) => r.goals],
    ["assists", "topassists", (r) => r.assists],
    ["yellow_cards", "topyellowcards", (r) => r.yellow_cards],
  ];

/** The lists of the competition's page, for a league without player statistics. Equal values share a place, as in the others. */
export function countedLists(lists: readonly LeaderList[]): HubList[] {
  const out: HubList[] = [];
  for (const [kind, name, read] of COUNTED) {
    const entries: HubEntry[] = [];
    for (const r of lists.find((l) => l.kind === name)?.rows ?? []) {
      const value = read(r);
      if (value === null) continue;
      const before = entries.at(-1);
      entries.push({
        rank: before && before.value === value ? before.rank : entries.length + 1,
        playerId: r.player_id,
        name: r.name ?? "—",
        team: r.team,
        value,
        total: null,
        minutes: r.minutes,
        photo: r.photo_url,
      });
    }
    if (entries.length) out.push({ kind, mode: "total", entries });
  }
  return out;
}

/** The provider's ids of its friendlies (national sides, women, clubs): matches of many countries, no season to lead. */
const FRIENDLIES: ReadonlySet<number> = new Set([10, 666, 667]);

/**
 * The competitions offered, most followed first: the ones PrediGol tracks with a season, by tier (1 first, unknown last), then by
 * how many matches they hold, then by name.
 */
export function hubCompetitions(all: readonly CompetitionSummary[]): CompetitionSummary[] {
  return all
    .filter(
      (c) => c.current_season !== null && c.fixtures > 0 && !FRIENDLIES.has(c.provider_league_id),
    )
    .sort(
      (a, b) =>
        Number(b.is_tracked) - Number(a.is_tracked) ||
        (a.tier ?? 99) - (b.tier ?? 99) ||
        b.fixtures - a.fixtures ||
        a.name.localeCompare(b.name),
    );
}

/** The list of competitions opens with these many: the ones most readers look for. */
const HUB_FIRST = 16;

/**
 * What the list of competitions offers (UX-560): the first ones, most followed first, and the rest by region and, inside it, by the name
 * the reader reads, which starts with the country. In a row, 240 of them had no order anybody could use.
 */
export function hubChoices<T extends Pick<CompetitionSummary, "country" | "country_code">>(
  competitions: readonly T[],
  label: (c: T) => string,
  first = HUB_FIRST,
): { first: T[]; regions: { region: Region; items: T[] }[] } {
  const rest = competitions.slice(first);
  return {
    first: competitions.slice(0, first),
    regions: REGIONS.map((region) => ({
      region,
      items: rest
        .filter((c) => regionOf(c.country, c.country_code) === region)
        .sort((a, b) => label(a).localeCompare(label(b))),
    })).filter((g) => g.items.length > 0),
  };
}

export interface PlayerFilters {
  position: PositionKey | null;
  /** The provider's English nationality, as sent; null for every one. */
  nationality: string | null;
}

/** The players a search's answer keeps under the position and nationality chosen. */
export function filterPlayers(
  players: readonly PlayerSummary[],
  f: PlayerFilters,
): PlayerSummary[] {
  return players.filter(
    (p) =>
      (f.position === null || positionKey(p.position) === f.position) &&
      (f.nationality === null || p.nationality === f.nationality),
  );
}

/** Nationalities as choices, each once, sorted by the label the reader reads. */
export function nationalityChoices(
  names: readonly (string | null)[],
  label: (english: string) => string,
): { value: string; label: string }[] {
  const seen = new Set(names.filter((n): n is string => !!n));
  return [...seen]
    .map((value) => ({ value, label: label(value) }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** How a leader's figure reads: a total as a whole number, a rate per 90 with two decimals, a mean rating with one or two. */
export function formatValue(value: number, mode: HubList["mode"], locale: string): string {
  const digits = mode === "total" ? 0 : 2;
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: mode === "total" ? 0 : mode === "mean" ? 1 : 2,
    maximumFractionDigits: digits,
  }).format(value);
}

/** The columns of «Explorar», in J01's order; the yellow cards only where there is room for them. */
export const COLUMNS: readonly SeasonSort[] = [
  "matches",
  "minutes",
  "goals",
  "assists",
  "shots_total",
  "shots_on_target",
  "shots_on_target_pct",
  "passes_key",
  "dribbles_success",
  "yellow_cards",
  "rating",
];
/** The figures that say little of a player with few minutes: in grey under the minimum. */
export const SHORT_IN_GREY: ReadonlySet<SeasonSort> = new Set(["shots_on_target_pct", "rating"]);

/** A cell of «Explorar»: «—» for what nobody measured, never a 0. */
export function cellText(row: SeasonPlayerRow, col: SeasonSort, locale: string): string {
  const value = row[col];
  if (value === null) return "—";
  if (col === "rating")
    return new Intl.NumberFormat(locale, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    }).format(value);
  const whole = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value);
  return col === "shots_on_target_pct" ? `${whole}\u00a0%` : whole;
}

export interface Did {
  key: "goals" | "assists" | "shots" | "onTarget" | "keyPasses" | "saves" | "cleanSheet";
  n: number;
}

/**
 * What a player did in the match that made him stand out, in up to two groups («1 gol y 1 asistencia · 3 tiros, 2 a puerta»): only
 * what the provider wrote, and only what he did. A goalkeeper: his saves and his clean sheet.
 */
export function whatHeDid(e: PlayerHighlight): Did[][] {
  const some = (key: Did["key"], n: number | null): Did[] => (n ? [{ key, n }] : []);
  if (e.position === "Goalkeeper")
    return [some("saves", e.saves), e.clean_sheet ? [{ key: "cleanSheet" as const, n: 1 }] : []]
      .filter((g) => g.length > 0)
      .slice(0, 2);
  const shots = some("shots", e.shots_total);
  return [
    [...some("goals", e.goals), ...some("assists", e.assists)],
    shots.length ? [...shots, ...some("onTarget", e.shots_on_target)] : [],
    some("keyPasses", e.passes_key),
  ]
    .filter((g) => g.length > 0)
    .slice(0, 2);
}
