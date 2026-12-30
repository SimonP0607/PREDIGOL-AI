/**
 * «Temporada a temporada» in a player's Trayectoria (UX-566): his seasons (`GET /players/{id}/career`, BE-152) as lines of a season with a club, each with
 * its competitions under it. A club's friendlies are told and never added; a national side's are matches of his like any other. Pure.
 */
import type { CareerSeason } from "@/lib/api/v1/types_career";

export const FIGURES = [
  "appearances",
  "starts",
  "minutes",
  "goals",
  "assists",
  "goals_conceded",
  "saves",
  "yellow_cards",
  "red_cards",
] as const;
export type Figure = (typeof FIGURES)[number];
export type Figures = Record<Figure, number | null>;

/** What the three columns of a phone say: a goalkeeper's own, in the place of his goals. */
export const SHORT: Record<"field" | "keeper", readonly Figure[]> = {
  field: ["appearances", "goals", "assists"],
  keeper: ["appearances", "goals_conceded", "saves"],
};
/** Every column of the desk. */
export const WHOLE: Record<"field" | "keeper", readonly Figure[]> = {
  field: ["appearances", "starts", "minutes", "goals", "assists", "yellow_cards", "red_cards"],
  keeper: [
    "appearances",
    "starts",
    "minutes",
    "goals_conceded",
    "saves",
    "yellow_cards",
    "red_cards",
  ],
};

export interface CareerLine {
  key: string;
  season: number;
  /** «2025-26», or «2025» where a season is a year. */
  name: string;
  team: string | null;
  team_id: number | null;
  logo: string | null;
  /** Its competitions, as they come: the one with most matches first, the friendlies last. */
  rows: CareerSeason[];
  sum: Figures;
}

/** Whether a row is added: a club's friendlies are not. */
export const counts = (r: CareerSeason): boolean => r.national || !r.friendly;

/** The figures of some rows together. One that none of them records is null: a dash, and not a 0. */
export function sumOf(rows: readonly CareerSeason[]): Figures {
  const out = {} as Figures;
  for (const f of FIGURES) {
    const known = rows.map((r) => r[f]).filter((v) => v !== null);
    out[f] = known.length > 0 ? known.reduce((a, b) => a + b, 0) : null;
  }
  return out;
}

export function seasonName(season: number, crosses: boolean | null | undefined): string {
  return crosses ? `${season}-${String((season + 1) % 100).padStart(2, "0")}` : String(season);
}

/** His seasons with clubs, or with national sides, in the order they come (the newest first). One of friendlies alone is not a season. */
export function linesOf(seasons: readonly CareerSeason[], national: boolean): CareerLine[] {
  const groups = new Map<string, CareerSeason[]>();
  for (const r of seasons) {
    if (r.national !== national) continue;
    const key = `${r.season}-${r.team_id ?? r.team ?? ""}`;
    groups.set(key, [...(groups.get(key) ?? []), r]);
  }
  const lines: CareerLine[] = [];
  for (const [key, rows] of groups) {
    const counted = rows.filter(counts);
    const first = counted[0];
    if (!first) continue;
    lines.push({
      key,
      season: first.season,
      name: seasonName(first.season, first.crosses_year),
      team: first.team,
      team_id: first.team_id,
      logo: first.team_logo,
      rows,
      sum: sumOf(counted),
    });
  }
  return lines;
}

/** Everything he did in those lines. */
export const totalOf = (lines: readonly CareerLine[]): Figures =>
  sumOf(lines.flatMap((l) => l.rows.filter(counts)));

/** «2003–2007», «2009»: years in a row said as one. */
export function yearsSaid(years: readonly number[]): string[] {
  const out: Array<[number, number]> = [];
  for (const y of [...new Set(years)].sort((a, b) => a - b)) {
    const last = out[out.length - 1];
    if (last && y === last[1] + 1) last[1] = y;
    else out.push([y, y]);
  }
  return out.flatMap(([a, b]) =>
    a === b ? [String(a)] : b === a + 1 ? [String(a), String(b)] : [`${a}–${b}`],
  );
}
