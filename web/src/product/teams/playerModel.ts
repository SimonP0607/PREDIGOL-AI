/**
 * The player's profile in tabs (Módulo de Jugadores, fase 2, UX-327; láminas J02 a J04 aprobadas por el dueño el
 * 18-dic-2026): the pure parts - how a height reads, the season to show, the form chart's points, the provider's words. The
 * tabs and the positions are in playerTabs.ts (they load at start-up).
 */
import type {
  PlayerMatch,
  PlayerSeason,
  PlayerTransfer,
  PlayerTrophy,
} from "@/lib/api/v1/types_center";
import { toNumber } from "@/lib/i18n/format";

/** A height in the reader's notation: 182 -> «1,82 m» (es), «1.82 m» (en). Null without one or when it cannot be a height. */
export function heightLabel(cm: number | null | undefined, locale: "es" | "en"): string | null {
  if (typeof cm !== "number" || !Number.isFinite(cm) || cm < 140 || cm > 220) return null;
  const metres = (cm / 100).toLocaleString(locale === "en" ? "en-US" : "es-ES", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return `${metres} m`;
}

/**
 * The season he is in: what «Temporada» offers to choose from, the first one shown. With his club first and then with his country, most
 * minutes first and then most goals. The API says which season it is (`current`, UX-502): the qualifiers of a cup of next year bear its
 * year, and by the highest number a man of the Premier League had four matches with his country as his whole season; the ones of a
 * World Cup last three years, and hid a season with his club for having more minutes. By the number only with an API that does not say it.
 */
export function latestSeasonRows(rows: readonly PlayerSeason[]): PlayerSeason[] {
  if (rows.length === 0) return [];
  const newest = Math.max(...rows.map((r) => r.season));
  const told = rows.some((r) => r.current);
  return rows
    .filter((r) => (told ? r.current : r.season === newest))
    .sort(
      (a, b) =>
        Number(a.national === true) - Number(b.national === true) ||
        (b.minutes ?? 0) - (a.minutes ?? 0) ||
        (b.apps ?? 0) - (a.apps ?? 0) ||
        (b.goals ?? 0) - (a.goals ?? 0),
    );
}

/** The matches he played, newest first: an unused substitute is not an appearance, and one without its minutes written is (UX-385). */
export function playedMatches(matches: readonly PlayerMatch[]): PlayerMatch[] {
  return matches
    .filter((m) => m.minutes !== 0)
    .sort((a, b) => b.kickoff_at.localeCompare(a.kickoff_at));
}

export interface FormPoint {
  fixtureId: number;
  opponent: string | null;
  minutes: number | null;
  goals: number;
  bench: boolean;
}

/** His last `n` matches played, oldest first: the chart reads from left (oldest) to right (newest). */
export function formPoints(matches: readonly PlayerMatch[], n: number): FormPoint[] {
  return playedMatches(matches)
    .slice(0, n)
    .reverse()
    .map((m) => ({
      fixtureId: m.fixture_id,
      opponent: m.opponent,
      minutes: m.minutes,
      goals: m.goals ?? 0,
      bench: m.substitute === true,
    }));
}

export interface FormSummary {
  played: number;
  starts: number;
  minutes: number;
  goals: number;
}

export function formSummary(points: readonly FormPoint[]): FormSummary {
  return {
    played: points.length,
    starts: points.filter((p) => !p.bench).length,
    minutes: points.reduce((s, p) => s + (p.minutes ?? 0), 0),
    goals: points.reduce((s, p) => s + p.goals, 0),
  };
}

/** The provider's 1-10 rating as a number; null when missing or its 0 (not rated). */
export function ratingOf(value: string | number | null | undefined): number | null {
  const n = toNumber(value);
  return n !== null && n > 0 ? n : null;
}

export type TransferKind = "loan" | "free" | "backFromLoan";

/**
 * The provider describes a transfer in English («Loan», «Free», «Back from Loan») or with a fee («€ 3.5M»): the words are
 * translated; a fee (it starts with a currency sign or a digit) goes in the reader's notation (`feeLabel`); anything else is left out,
 * never shown in the provider's English.
 */
export function transferType(raw: string | null | undefined): TransferKind | "fee" | null {
  const s = (raw ?? "").trim();
  if (!s) return null;
  const low = s.toLowerCase();
  if (low === "loan") return "loan";
  if (low === "free" || low === "free agent") return "free";
  if (low === "back from loan") return "backFromLoan";
  if (/^[€$£¥]|^\d/.test(s)) return "fee";
  return null;
}

/** A fee in the reader's notation: «€ 3.5M» -> «3,5 M €» (es), «€3.5M» (en). What is written any other way stays as it came. */
export function feeLabel(raw: string, locale: "es" | "en"): string {
  const said = /^€\s*(\d+(?:\.\d+)?)\s*([MK])$/i.exec(raw.trim());
  if (!said) return raw.trim();
  const amount = Number(said[1]).toLocaleString(locale === "en" ? "en-US" : "es-ES", {
    maximumFractionDigits: 2,
  });
  const unit = said[2]!.toUpperCase();
  // the amount and its unit never part at the end of a line
  if (locale === "en") return `€${amount}${unit}`;
  return unit === "M" ? `${amount}\u00a0M\u00a0€` : `${amount}\u00a0mil\u00a0€`;
}

const MONTH_MS = 31 * 86_400_000;

/**
 * A move written twice is one (UX-558): the same two clubs within a month («5 jul 2025» and «4 jul 2025»). It keeps the first day it was
 * written on and what is known of it. The rows come newest first; a loan of the next season is another move.
 */
export function moves<
  T extends Pick<PlayerTransfer, "transfer_date" | "type" | "team_in" | "team_out">,
>(rows: readonly T[]): T[] {
  const out: T[] = [];
  for (const row of rows) {
    const i = out.findIndex(
      (x) =>
        x.team_in === row.team_in &&
        x.team_out === row.team_out &&
        x.transfer_date !== null &&
        row.transfer_date !== null &&
        Math.abs(Date.parse(x.transfer_date) - Date.parse(row.transfer_date)) <= MONTH_MS,
    );
    const same = out[i];
    if (!same) out.push(row);
    else out[i] = transferType(row.type) === null ? { ...row, type: same.type } : row;
  }
  return out;
}

/** The honours his page shows before «Ver todo» (UX-347). */
export const TROPHIES_SHOWN = 12;

/** The last year a season names: 2024 for «2022/2024» and for «2024 Germany»; 0 when it names none. */
const lastYear = (season: string | null): number =>
  Math.max(0, ...(season?.match(/\d{4}/g) ?? []).map(Number));

/** His honours, the newest first and, within a year, what he won before what he lost; the provider lists them in no order. */
export function trophyRows(rows: readonly PlayerTrophy[]): PlayerTrophy[] {
  const won = (x: PlayerTrophy) => (trophyPlace(x.place) === "winner" ? 0 : 1);
  return rows
    .filter((x) => x.league)
    .sort((a, b) => lastYear(b.season) - lastYear(a.season) || won(a) - won(b));
}

export type TrophyPlace = "winner" | "second";

/** «Winner» and «2nd Place» are said in the reader's language; any other place is left out. */
export function trophyPlace(raw: string | null | undefined): TrophyPlace | null {
  const s = (raw ?? "").trim().toLowerCase();
  if (s === "winner") return "winner";
  if (s === "2nd place" || s === "runner-up") return "second";
  return null;
}
