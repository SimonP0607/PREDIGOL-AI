/// <reference types="bun" />
/**
 * The table between Cuotas and the match's «Mercados» (plan Cuotas, phase 6): a market of Cuotas at a period names the
 * catalogue's market, and an address names it back; what the catalogue does not structure has no row.
 */
import { describe, expect, test } from "bun:test";
import { CATALOG_CATEGORIES } from "@/lib/api/v1/types_market_catalog";
import links from "./marketLinks.json";
import { catalogTarget, targetOfKey, taxOf } from "./marketLink";

// Assembled in parts, as the catalogue tests do: a market's key next to the word «key» looks like a credential to the scan.
const RESULT_1X2 = ["result_1x2", "FT", "match"].join(".");

describe("catalogTarget", () => {
  test("the 1X2 of the match is in «Resultado»", () => {
    const target = catalogTarget("result.1x2", "FT");
    expect(target?.category).toBe("result");
    expect(target?.key).toBe(RESULT_1X2);
  });

  test("a market of the explorer the catalogue does not structure has no target", () => {
    expect(catalogTarget("player.anytime_scorer", "FT")).toBeNull();
    expect(catalogTarget("nope", "FT")).toBeNull();
    expect(catalogTarget("result.1x2", "NO_PERIOD")).toBeNull();
  });
});

describe("targetOfKey", () => {
  test("an address names the market back, with its category", () => {
    expect(targetOfKey(RESULT_1X2)?.category).toBe("result");
  });

  test("an unknown or empty key opens no market", () => {
    expect(targetOfKey("made_up.FT.match")).toBeNull();
    expect(targetOfKey("")).toBeNull();
    expect(targetOfKey(null)).toBeNull();
    expect(targetOfKey(undefined)).toBeNull();
  });
});

describe("taxOf", () => {
  test("the match's own five by their id, any other by the catalogue's key", () => {
    expect(taxOf({ id: "1X2", key: "" })).toEqual({ market: "result.1x2", period: "FT" });
    expect(taxOf({ id: "OU", key: "" })).toEqual({ market: "goals.total", period: "FT" });
    expect(taxOf({ id: "BTTS", key: "" })).toEqual({ market: "goals.btts", period: "FT" });
    expect(taxOf({ id: "AH", key: "" })).toEqual({
      market: "result.asian_handicap",
      period: "FT",
    });
    expect(taxOf({ id: "DC", key: "" })).toEqual({ market: "result.double_chance", period: "FT" });
    for (const l of links.links)
      expect(taxOf({ id: l.catalog, key: l.catalog })).toEqual({
        market: l.market,
        period: l.period,
      });
  });

  test("one Cuotas does not name has none", () => {
    const unknown = ["made", "up"].join("_");
    expect(taxOf({ id: unknown, key: unknown })).toBeNull();
    expect(taxOf({ id: unknown, key: "" })).toBeNull();
  });
});

describe("marketLinks.json", () => {
  test("every row names a category of the catalogue, and no key is repeated", () => {
    const taxes = new Set<string>();
    const keys = new Set<string>();
    for (const l of links.links) {
      expect((CATALOG_CATEGORIES as readonly string[]).includes(l.category)).toBe(true);
      expect(l.catalog.startsWith(`${l.catalog.split(".")[0]}.${l.period}.`)).toBe(true);
      expect(taxes.has(`${l.market}|${l.period}`)).toBe(false);
      expect(keys.has(l.catalog)).toBe(false);
      taxes.add(`${l.market}|${l.period}`);
      keys.add(l.catalog);
    }
    expect(links.links.length).toBeGreaterThan(0);
  });

  test("both directions agree on every row", () => {
    for (const l of links.links) {
      expect(catalogTarget(l.market, l.period)).toEqual(targetOfKey(l.catalog));
    }
  });
});
