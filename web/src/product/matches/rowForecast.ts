/**
 * The forecast and the pick of a row of the list (lámina P01, UX-254; contract IA-231). Apart from model.ts on purpose:
 * only the row draws them, and model.ts travels in the first visit's JS.
 */
import type { MatchItem } from "./model";

export interface RowForecast {
  /** Shares of one, as the API gave them. */
  home: number;
  draw: number;
  away: number;
  /** The most probable outcome (a tie keeps the order home, draw, away) and its whole percent. */
  top: "home" | "draw" | "away";
  topPercent: number;
  /** UNCALIBRATED: the model's own number («estimación preliminar»). */
  preliminary: boolean;
}

/**
 * The forecast of a row (lámina P01, UX-254): only of a match still to be played, and only a whole one - three finite
 * shares whose sum is one (within a rounding), never a bar made of what is missing. Nothing is computed beyond the
 * most probable outcome: the numbers are the ones the match's own page shows (IA-231).
 */
export function rowForecast(item: MatchItem): RowForecast | null {
  const f = item.match.forecast;
  if (!f || item.group !== "scheduled") return null;
  const home = Number(f.home);
  const draw = Number(f.draw);
  const away = Number(f.away);
  const shares = [home, draw, away];
  if (shares.some((x) => !Number.isFinite(x) || x < 0)) return null;
  const sum = home + draw + away;
  if (sum < 0.97 || sum > 1.03) return null;
  const top = home >= draw && home >= away ? "home" : draw >= away ? "draw" : "away";
  const value = top === "home" ? home : top === "draw" ? draw : away;
  return {
    home,
    draw,
    away,
    top,
    topPercent: Math.round(value * 100),
    preliminary: f.calibration === "UNCALIBRATED",
  };
}

/** The «Pick» mark: PrediGol's Picks tab shows this match a pick now (IA-231), only while it is still to be played. */
export function rowHasPick(item: MatchItem): boolean {
  return item.match.has_pick === true && (item.group === "scheduled" || item.group === "live");
}
