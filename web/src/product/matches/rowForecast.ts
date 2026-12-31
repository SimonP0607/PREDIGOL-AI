/**
 * The forecast and the pick of a row of the list (lámina P01, UX-254; contract IA-231). Apart from model.ts on purpose:
 * only the row draws them, and model.ts travels in the first visit's JS.
 */
import type { MatchSummary } from "@/lib/api/v1/types";
import type { ForecastMarket } from "@/lib/api/v1/types_forecast";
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
 * The three shares of a match as the API gave them: only a whole set - three finite shares whose sum is one (within a rounding), never one
 * made of what is missing. Nothing is computed beyond the most probable outcome: the numbers are the ones the match's own page shows
 * (IA-231). Of a match that began, the last one said before its kick-off.
 */
export function sharesOf(match: Pick<MatchSummary, "forecast">): RowForecast | null {
  const f = match.forecast;
  if (!f) return null;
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

/** The same of a match's own forecast, which comes market by market: «quién gana» (UX-623). */
export function sharesOfMarket(
  market: Pick<ForecastMarket, "outcomes" | "calibration" | "known_at"> | undefined,
): RowForecast | null {
  if (!market) return null;
  const of = (selection: string) =>
    market.outcomes.find((o) => o.selection === selection)?.probability;
  const [home, draw, away] = [of("Home"), of("Draw"), of("Away")];
  if (home === undefined || draw === undefined || away === undefined) return null;
  const { calibration, known_at } = market;
  return sharesOf({ forecast: { home, draw, away, calibration, known_at } });
}

/** The forecast of a row (lámina P01, UX-254): only of a match still to be played. */
export function rowForecast(item: MatchItem): RowForecast | null {
  return item.group === "scheduled" ? sharesOf(item.match) : null;
}

/** The «Pick» mark: PrediGol's Picks tab shows this match a pick now (IA-231), only while it is still to be played. */
export function rowHasPick(item: MatchItem): boolean {
  return item.match.has_pick === true && (item.group === "scheduled" || item.group === "live");
}
