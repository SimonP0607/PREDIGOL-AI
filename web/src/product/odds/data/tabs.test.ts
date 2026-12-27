/// <reference types="bun" />
/**
 * The families of «Más mercados» (plan Cuotas, section 5; UX-514) - seven and «Más», only those with data, each with its matches -,
 * «Principales» as the five classic markets and the rest of Resultado, «Hándicaps» as a view over every family's handicaps (which stay in
 * their own family), the periods of a market across the families it is filed in, and the market search.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { fakeFamilies } from "./fake";
import type { OddsFamily } from "./model";
import { buildTabs, periodOf, searchMarkets, type FamilyTab, type TabKey } from "./tabs";

setLocale("es");
afterAll(() => setLocale("es"));

const tabs = buildTabs(fakeFamilies().families);
const tab = (key: TabKey): FamilyTab => {
  const found = tabs.find((x) => x.key === key);
  if (!found) throw new Error(`no tab ${key}`);
  return found;
};
const keys = (key: TabKey) => tab(key).markets.map((m) => m.key);

describe("the family tabs", () => {
  test("the families a reader follows come right after «Principales»; the same tabs otherwise (AP-B05)", () => {
    const order = (followed: string[]) =>
      buildTabs(fakeFamilies().families, followed).map((x) => x.key);
    expect(order([])).toEqual(tabs.map((x) => x.key));
    expect(order(["cards", "corners"])).toEqual([
      "main",
      "cards",
      "corners",
      "goals",
      "halves",
      "handicaps",
      "players",
      "more",
    ]);
    expect(order(["unknown"])).toEqual(tabs.map((x) => x.key));
    expect([...order(["cards"])].sort()).toEqual(tabs.map((x) => x.key).sort());
  });

  test("seven at most and «Más», in the plan's order, other sports left out", () => {
    expect(tabs.map((x) => x.key)).toEqual([
      "main",
      "goals",
      "halves",
      "handicaps",
      "corners",
      "cards",
      "players",
      "more",
    ]);
    expect(tabs.flatMap((x) => x.markets.map((m) => m.key))).not.toContain("other.player_singles");
  });

  test("only the families with prices in the window: no cards, no «Tarjetas»", () => {
    const families: OddsFamily[] = fakeFamilies().families.filter((f) => f.key !== "cards");
    expect(buildTabs(families).map((x) => x.key)).not.toContain("cards");
    expect(buildTabs([])).toEqual([]);
    expect(buildTabs(undefined)).toEqual([]);
  });

  test("each tab carries its number of matches: its family's own where it has one", () => {
    expect(tab("main").fixtures).toBe(5);
    expect(tab("cards").fixtures).toBe(2);
    expect(tab("players").fixtures).toBe(3);
    // «Más»: shots (1), goalkeepers (1) and timing (4) - the busiest of them
    expect(tab("more").fixtures).toBe(4);
    // «Hándicaps»: no family of its own, its busiest market
    expect(tab("handicaps").fixtures).toBe(5);
  });

  test("«Principales» is today's five, in today's order, and the rest of Resultado", () => {
    expect(keys("main")).toEqual([
      "result.1x2",
      "goals.total",
      "goals.btts",
      "result.asian_handicap",
      "result.double_chance",
      "result.draw_no_bet",
      "result.european_handicap",
    ]);
    // a team's total is not one of the five: it stays in «Goles» only
    expect(keys("main")).not.toContain("goals.total.home");
    // a team's market right after the match's: «Más/menos», «Más/menos · Local», then the next market
    expect(keys("goals")).toEqual([
      "goals.total",
      "goals.total.home",
      "goals.btts",
      "goals.correct_score",
    ]);
  });

  test("«Hándicaps» gathers the Asian and European handicaps of every family, which stay in their own", () => {
    expect(keys("handicaps")).toEqual([
      "result.asian_handicap",
      "result.european_handicap",
      "corners.asian_handicap",
    ]);
    expect(keys("main")).toContain("result.asian_handicap");
    expect(keys("corners")).toContain("corners.asian_handicap");
  });

  test("«Más» groups its families in order: shots, goalkeepers, specials, timing...", () => {
    expect(tab("more").markets.map((m) => [m.family, m.key])).toEqual([
      ["shots", "shots.on_target"],
      ["saves", "keeper.saves"],
      ["timing", "goals.first_team_to_score"],
    ]);
  });
});

describe("a market's periods", () => {
  const goalsTotal = (key: TabKey) => tab(key).markets.find((m) => m.key === "goals.total");

  test("are those of every family it is filed in, each with its matches when the families say so exactly", () => {
    expect(goalsTotal("goals")?.periods).toEqual([
      { period: "FT", fixtures: 5 },
      { period: "1H", fixtures: 4 },
    ]);
    const corners = tab("corners").markets.find((m) => m.key === "corners.total");
    expect(corners?.periods).toEqual([
      { period: "FT", fixtures: 5 },
      { period: "1H", fixtures: 3 },
    ]);
    // one entry for two halves: how many matches each has is not known
    const result = tab("main").markets.find((m) => m.key === "result.1x2");
    expect(result?.periods).toEqual([
      { period: "FT", fixtures: 5 },
      { period: "1H", fixtures: null },
      { period: "2H", fixtures: null },
    ]);
  });

  test("open on the tab's own: the match in «Goles», the first half in its own", () => {
    expect(goalsTotal("goals")?.defaultPeriod).toBe("FT");
    expect(goalsTotal("halves")?.defaultPeriod).toBe("1H");
    const market = goalsTotal("halves")!;
    expect(periodOf(market, "FT")).toBe("FT");
    expect(periodOf(market, "2H")).toBe("1H");
    expect(periodOf(market, null)).toBe("1H");
  });
});

describe("the market search", () => {
  const find = (q: string) => searchMarkets(tabs, q).map((h) => `${h.tab}:${h.market.key}`);

  test("«córners» offers the corners markets, in their own tab, the first to jump to", () => {
    expect(find("córners")).toEqual(["corners:corners.total", "corners:corners.asian_handicap"]);
    expect(find("CORNERS")[0]).toBe("corners:corners.total");
  });

  test("«goleador» finds the scorers, «hándicap» every handicap once, in its own family's tab", () => {
    expect(find("goleador")).toEqual(["players:player.anytime_scorer"]);
    expect(find("handicap asiatico")).toEqual([
      "main:result.asian_handicap",
      "corners:corners.asian_handicap",
    ]);
    expect(find("más/menos goles")).toContain("goals:goals.total");
  });

  test("too short, or nothing: no market", () => {
    expect(find("co")).toEqual([]);
    expect(find("Brighton")).toEqual([]);
  });
});
