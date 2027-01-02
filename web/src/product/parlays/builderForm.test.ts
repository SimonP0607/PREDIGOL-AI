/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import type { BuilderLeg, BuilderOption } from "@/lib/api/v1/types_builder";
import { setLocale } from "@/lib/i18n";
import {
  DEFAULT_BUILDER,
  READING_BUILDER,
  adviceFor,
  builtToSlip,
  competitionsLike,
  extraFilters,
  formIssues,
  legsBody,
  parsePrice,
  toBuilderQuery,
  toggled,
  withLegs,
  withTotal,
} from "./builderForm";

describe("the automatic parlay builder's form (REVIEW point 15)", () => {
  test("a price is typed with a comma or a point", () => {
    expect(parsePrice("")).toBeNull();
    expect(parsePrice(" 1,5 ")).toBe(1.5);
    expect(parsePrice("2.25")).toBe(2.25);
    expect(Number.isNaN(parsePrice("1,5,0") ?? 0)).toBe(true);
    expect(Number.isNaN(parsePrice("abc") ?? 0)).toBe(true);
  });

  test("the form says what is wrong before anything is asked", () => {
    expect(formIssues(DEFAULT_BUILDER)).toEqual([]);
    expect(formIssues({ ...DEFAULT_BUILDER, minOdds: "1" })).toEqual(["minOdds"]);
    expect(formIssues({ ...DEFAULT_BUILDER, minOdds: "3", maxOdds: "2" })).toEqual(["oddsOrder"]);
    expect(formIssues({ ...DEFAULT_BUILDER, maxTotal: "1" })).toEqual(["maxTotal"]);
    expect(formIssues({ ...DEFAULT_BUILDER, maxOdds: "x" })).toEqual(["maxOdds"]);
    expect(formIssues({ ...DEFAULT_BUILDER, minLegs: 5, maxLegs: 4 })).toEqual(["legs"]);
  });

  test("the query is canonical: the same request is the same cache entry", () => {
    const q = toBuilderQuery({
      ...DEFAULT_BUILDER,
      markets: ["OU", "1X2", "OU"],
      competitions: [9, 2, 9],
      minOdds: "1,5",
      maxTotal: "20",
    });
    expect(q).toEqual({
      hours: 24,
      min_legs: 2,
      max_legs: 4,
      market: ["1X2", "OU"],
      competition_id: [2, 9],
      min_odds: "1.5",
      max_odds: undefined,
      max_total_odds: "20",
    });
    expect(toBuilderQuery(DEFAULT_BUILDER).market).toBeUndefined();
  });

  test("what it should pay brings the selections and the days it takes to get there (IA-730)", () => {
    const room = (total: string) => {
      const f = withTotal(DEFAULT_BUILDER, total);
      return [f.minLegs, f.maxLegs, f.hours];
    };
    expect(["2", "5", "20", "200", "3,5", "60"].map(room)).toEqual([
      [2, 4, 24],
      [2, 8, 24],
      [2, 15, 48],
      [2, 20, 48],
      [2, 8, 24],
      [2, 20, 48],
    ]);
    // while it is being typed nothing else moves
    expect(withTotal({ ...DEFAULT_BUILDER, maxLegs: 6 }, "")).toMatchObject({
      total: "",
      maxLegs: 6,
    });
    expect(withTotal(READING_BUILDER, "2", true)).toMatchObject({ total: "2", typed: true }); // on the way to «25»
    expect(withTotal(withTotal(READING_BUILDER, "25", true), "5").typed).toBe(false);
    expect(formIssues(withTotal(DEFAULT_BUILDER, "1"))).toEqual(["total"]);
    expect(formIssues(withTotal(DEFAULT_BUILDER, "2000"))).toEqual(["total"]);
  });

  test("the builder of the readings is asked for odds, reasons and a house; the one of before, for none of them (IA-730)", () => {
    expect(toBuilderQuery(READING_BUILDER)).toEqual({
      hours: 24,
      min_legs: 2,
      max_legs: 8,
      total_odds: "5",
      reasoned: true,
    });
    expect(toBuilderQuery({ ...READING_BUILDER, reasoned: false, house: 8 })).toMatchObject({
      total_odds: "5",
      bookmaker_id: 8,
    });
    const before = toBuilderQuery(DEFAULT_BUILDER);
    expect([before.total_odds, before.reasoned, before.bookmaker_id]).toEqual([
      undefined,
      undefined,
      undefined,
    ]);
    expect(extraFilters(READING_BUILDER)).toBe(0);
    expect(extraFilters({ ...READING_BUILDER, house: 8 })).toBe(1);
  });

  test("a competition is found by its name or its country, in the reader's words and without accents (UX-467, UX-468)", () => {
    setLocale("es");
    const option = (id: number, name: string, country: string | null): BuilderOption => ({
      competition: { id, name, country, logo_url: null, flag_url: null },
      selections: 3,
    });
    const options = [
      option(1, "LaLiga", "Spain"),
      option(2, "Süper Lig", "Turkey"),
      option(3, "CONMEBOL Libertadores", "World"),
    ];
    const found = (typed: string) => competitionsLike(options, typed).map((o) => o.competition.id);
    expect(found("")).toEqual([1, 2, 3]);
    expect(found("España")).toEqual([1]);
    expect(found("espana")).toEqual([1]);
    expect(found("Spain")).toEqual([1]);
    expect(found("super")).toEqual([2]);
    expect(found("turquia")).toEqual([2]);
    expect(found("zzqx")).toEqual([]);
  });

  test("the legs never make an impossible pair", () => {
    expect(withLegs(DEFAULT_BUILDER, "min", 6)).toMatchObject({ minLegs: 6, maxLegs: 6 });
    expect(withLegs({ ...DEFAULT_BUILDER, minLegs: 5, maxLegs: 6 }, "max", 3)).toMatchObject({
      minLegs: 3,
      maxLegs: 3,
    });
    expect(withLegs(DEFAULT_BUILDER, "max", 99).maxLegs).toBe(20);
    expect(withLegs(DEFAULT_BUILDER, "min", 0).minLegs).toBe(2);
  });

  test("a multi-choice filter toggles one item", () => {
    expect(toggled(["1X2"], "OU")).toEqual(["1X2", "OU"]);
    expect(toggled(["1X2", "OU"], "1X2")).toEqual(["OU"]);
  });

  test("the answer goes to Mi parlay and to the save request as the slip would send it", () => {
    const leg = {
      fixture_id: 7,
      market_key: "OU",
      selection: "Over",
      line: "2.50",
      home: { id: 1, name: "A", logo_url: null },
      away: { id: 2, name: "B", logo_url: null },
      kickoff_at: "2032-08-01T15:00:00Z",
      odds: "2.10",
      bookmaker: "Book",
      p_model: "0.55",
    } as unknown as BuilderLeg;
    const [slip] = builtToSlip([leg]);
    expect(slip).toMatchObject({ key: "7|OU|Over|2.5", line: "2.5", odds: "2.10", home: "A" });
    expect(legsBody([leg])).toEqual([
      { fixture_id: 7, market_key: "OU", selection: "Over", line: "2.5" },
    ]);
  });

  test("the advice follows the reason there is no parlay", () => {
    expect(adviceFor("no_match")).toBe("filters");
    expect(adviceFor("total_odds_cap")).toBe("cap");
    expect(adviceFor("no_growth")).toBe("widen");
    expect(adviceFor("no_candidates")).toBe("wait");
    expect(adviceFor("risk_cap")).toBe("widen");
    expect(adviceFor("not_reviewed")).toBe("wait");
  });
});
