/**
 * The forecasts of a day (UX-617): of every match of it that has one, the likeliest of its three outcomes as the match's own page says it,
 * how many of a hundred like it have come true - the last ninety days, as «Cómo le va a PrediGol» counts them - and, once the match is
 * over, whether it did. Two lists come out of it: the matches with a clear favourite and the ones anybody can win. Pure, and no figure of
 * its own: both come from the API.
 */
import type { CalibrationBin, Transparency } from "@/lib/api/v1/types_transparency";
import { toNumber } from "@/lib/i18n/format";
import type { MatchItem } from "@/product/matches/model";
import { isMain, placeOf } from "@/product/matches/order";
import { sharesOf, type RowForecast } from "@/product/matches/rowForecast";

/** From this share on, the likeliest outcome is a clear one: it happens more often than not. */
export const CLEAR = 0.5;
/** Under this one, nobody stands out: with three outcomes, the likeliest of an even match is around 0.35 to 0.42. */
export const EVEN = 0.45;
/** What each list opens with, and the day - or what is left of it - that needs no lists: it is read whole, by the hour. */
export const CLEAR_FIRST = 5;
export const EVEN_FIRST = 3;
export const WHOLE = 8;
/** One match says nothing of how a day goes: what it came to is told from this many on. */
export const TOLD = 3;
/** A Saturday has two hundred: a list grows by this many at a time. */
export const MORE = 40;

export interface DayForecast extends RowForecast {
  item: MatchItem;
  /** The share of the likeliest outcome. */
  value: number;
  /** Of a hundred forecasts like it, how many came true; null when there are not enough to say it. */
  happens: number | null;
  /** Whether it happened, in regular time; null until the match has its result. */
  hit: boolean | null;
}

/** The ranges of «quién gana» whose outcome is known, or none while the record is not open or cannot be read. */
export function winnerBins(data: Transparency | null | undefined): readonly CalibrationBin[] {
  const f = data?.forecasts.find((x) => x.market === "1X2");
  return f?.state === "CALIBRATED" ? f.bins : [];
}

/** Of a hundred times something like `share` was said, how many it happened. */
export function happensOf(bins: readonly CalibrationBin[], share: number): number | null {
  const bin = bins.find((b) => {
    const [low, high] = [toNumber(b.low), toNumber(b.high)];
    return low !== null && high !== null && share >= low && (share < high || high >= 1);
  });
  const seen = toNumber(bin?.observed);
  return seen === null ? null : Math.round(seen * 100);
}

const OUTCOME = { Home: "home", Draw: "draw", Away: "away" } as const;

export function dayForecasts(
  items: readonly MatchItem[],
  bins: readonly CalibrationBin[],
): DayForecast[] {
  return items.flatMap((item) => {
    // one that will not be played, or whose result nobody has said, is not a forecast to read
    if (item.group === "postponed" || item.group === "cancelled") return [];
    const f = sharesOf(item.match);
    if (!f || f.preliminary) return [];
    const value = f[f.top];
    const score = item.group === "finished" ? item.match.score : null;
    return [
      {
        ...f,
        item,
        value,
        happens: happensOf(bins, value),
        hit: score ? OUTCOME[score.outcome_1x2] === f.top : null,
      },
    ];
  });
}

/** The matches with a clear favourite, the clearest first. */
export function clearOnes(all: readonly DayForecast[]): DayForecast[] {
  return all.filter((f) => f.value >= CLEAR).sort((a, b) => b.value - a.value);
}

/** The matches anybody can win, the most even first. */
export function evenOnes(all: readonly DayForecast[]): DayForecast[] {
  return all.filter((f) => f.value < EVEN).sort((a, b) => a.value - b.value);
}

/** The matches of the leagues that open by themselves in Partidos. */
export function mainOnes(all: readonly DayForecast[]): DayForecast[] {
  return all.filter((f) => isMain(f.item.match.competition));
}

/** How near a league is to what most readers look for (`placeOf`): the main ones, the ones that follow, the rest. */
const nearness = (f: DayForecast): number => {
  const place = placeOf(f.item.match.competition);
  return place < 200 ? 0 : place < 1000 ? 1 : 2;
};

/**
 * The few a list opens with: the ones of the main leagues before the rest, which on a Saturday are nine of every ten - and, once chosen,
 * in the list's own order. `main` says that they are all of those leagues while others are left out, so that the list can say it.
 */
export function firstOf(
  list: readonly DayForecast[],
  n: number,
): { rows: DayForecast[]; main: boolean } {
  const chosen = new Set([...list].sort((a, b) => nearness(a) - nearness(b)).slice(0, n));
  const main = mainOnes(list).length;
  return {
    rows: list.filter((f) => chosen.has(f)),
    main: main >= n && main < list.length,
  };
}

const LEFT: ReadonlySet<MatchItem["group"]> = new Set(["scheduled", "live"]);

/** The matches still to be played or being played, by the hour, and the rest - one whose result nobody has said yet too -: the last first. */
export function halves(all: readonly DayForecast[]): { left: DayForecast[]; over: DayForecast[] } {
  return {
    left: all.filter((f) => LEFT.has(f.item.group)),
    over: all.filter((f) => !LEFT.has(f.item.group)).reverse(),
  };
}

/**
 * What they came to: of the ones with their result, in how many the likeliest outcome was the one, and in how many it was to be expected. What
 * is said at 52 % fails almost as often as it comes true: 25 of 50 says nothing without the 26 it had to be.
 */
export function dayHits(all: readonly DayForecast[]): {
  hits: number;
  count: number;
  expected: number;
} {
  const over = all.filter((f) => f.hit !== null);
  return {
    hits: over.filter((f) => f.hit).length,
    count: over.length,
    expected: Math.round(over.reduce((sum, f) => sum + f.value, 0)),
  };
}
