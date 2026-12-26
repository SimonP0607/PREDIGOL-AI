/// <reference types="bun" />
/** The order of a day's competitions for a reader in Colombia (UX-508) and which of them open by themselves. */
import { describe, expect, test } from "bun:test";
import { isMain, placeOf } from "./order";

const c = (provider_league_id: number, priority_group?: number) => ({
  provider_league_id,
  ...(priority_group === undefined ? {} : { priority_group }),
});

describe("the order of the competitions", () => {
  test("what most readers here look for, before the alphabet", () => {
    const names: Record<string, ReturnType<typeof c>> = {
      "A-League": c(188, 4),
      Championship: c(40, 4),
      "Serie B": c(136, 4),
      Libertadores: c(13, 2),
      "Primera A": c(239, 4),
      "La Liga": c(140, 1),
      "Copa del Rey": c(143, 4),
      "Champions League": c(2, 1),
      "Serie A (Brazil)": c(71, 4),
      "Premier League": c(39, 1),
    };
    const order = Object.entries(names)
      .sort(([, a], [, b]) => placeOf(a) - placeOf(b))
      .map(([name]) => name);
    expect(order).toEqual([
      "Primera A",
      "Libertadores",
      "Champions League",
      "Premier League",
      "La Liga",
      "Copa del Rey",
      "Serie A (Brazil)",
      "Championship",
      "Serie B",
      "A-League",
    ]);
  });

  test("a big one no list names goes with the big ones; the rest, after every list", () => {
    // the AFC Champions League: the API's group 2
    expect(isMain(c(17, 2))).toBe(true);
    expect(placeOf(c(17, 2))).toBeGreaterThan(placeOf(c(32, 3)));
    expect(placeOf(c(17, 2))).toBeLessThan(placeOf(c(143, 4)));
    for (const other of [c(188, 4), c(188), c(999, 0), c(999, 9)]) {
      expect(isMain(other)).toBe(false);
      expect(placeOf(other)).toBeGreaterThan(placeOf(c(129, 4)));
    }
  });

  test("the Colombian league opens by itself; the cups and second divisions wait closed", () => {
    expect(isMain(c(239, 4))).toBe(true);
    expect(isMain(c(143, 4))).toBe(false);
    expect(isMain(c(40, 4))).toBe(false);
  });
});
