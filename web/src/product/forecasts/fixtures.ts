/** Matches, ranges and a record to test the forecasts of a day with: nothing here is a real match. */
import type { CalibrationBin, Transparency } from "@/lib/api/v1/types_transparency";
import type { MatchItem } from "@/product/matches/model";

const bin = (low: string, high: string, predicted: string, observed: string): CalibrationBin =>
  ({ low, high, predicted, observed, n: 500 }) as CalibrationBin;

export const BINS: readonly CalibrationBin[] = [
  bin("0.2", "0.3", "0.250", "0.249"),
  bin("0.3", "0.4", "0.346", "0.346"),
  bin("0.4", "0.5", "0.449", "0.459"),
  bin("0.5", "0.6", "0.546", "0.541"),
  bin("0.6", "0.7", "0.647", "0.639"),
  bin("0.9", "1", "0.928", "0.939"),
];

export const record = (): Transparency =>
  ({
    calibration_days: 90,
    forecasts: [
      {
        market: "1X2",
        line: "0",
        state: "CALIBRATED",
        matches: 6530,
        calibrated: 5728,
        selection: null,
        bins: [...BINS],
        omitted: 0,
      },
    ],
  }) as unknown as Transparency;

/** A match of the day: `forecast` is «local/empate/visitante» in percent, or null when it has none. */
export function item(
  id: number,
  forecast: string | null,
  {
    group = "scheduled",
    score = null,
    pens = null,
    league = 9000 + id,
    preliminary = false,
    kickoff = "2026-12-31T18:00:00Z",
    pick = false,
  }: {
    group?: MatchItem["group"];
    score?: readonly [number, number] | null;
    pens?: readonly [number, number] | null;
    /** The feed's number of its league: 39, the Premier League. */
    league?: number;
    preliminary?: boolean;
    kickoff?: string;
    pick?: boolean;
  } = {},
): MatchItem {
  const [home, draw, away] = (forecast ?? "").split("/").map((x) => String(Number(x) / 100));
  const status = { scheduled: "NS", live: "2H", finished: "FT", awaiting: "NS" } as const;
  return {
    group,
    live: null,
    match: {
      id,
      kickoff_at: kickoff,
      hour_unsaid: false,
      status_short: status[group as keyof typeof status] ?? "PST",
      status_group: group,
      competition: {
        id: league,
        name: `Liga ${league}`,
        country: null,
        provider_league_id: league,
        priority_group: 4,
        logo_url: null,
        flag_url: null,
      },
      home: { id: id * 10, name: `Local ${id}`, logo_url: null },
      away: { id: id * 10 + 1, name: `Visita ${id}`, logo_url: null },
      score: score && {
        home: score[0],
        away: score[1],
        pen_home: pens?.[0] ?? null,
        pen_away: pens?.[1] ?? null,
        outcome_1x2: score[0] > score[1] ? "Home" : score[0] < score[1] ? "Away" : "Draw",
      },
      has_pick: pick,
      forecast: forecast && {
        home,
        draw,
        away,
        calibration: preliminary ? "UNCALIBRATED" : "CALIBRATED",
        known_at: "2026-12-31T07:00:00Z",
      },
    },
  } as unknown as MatchItem;
}
