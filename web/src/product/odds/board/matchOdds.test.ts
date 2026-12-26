/// <reference types="bun" />
/** Every price of a match (UX-514): the market the reader came from first, then the main three, the rest by family; and its search. */
import { afterAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { fakeBook, FAKE_NOW, MARKETS } from "../data/fake";
import { bookView, lineAt } from "./MatchOdds";

setLocale("es");
afterAll(() => setLocale("es"));

const book = {
  families: Object.keys(MARKETS).flatMap((f) => fakeBook(7820, f, FAKE_NOW).families),
};
const sides = { home: "Real Madrid", away: "Sevilla" };
const keys = (v: ReturnType<typeof bookView>) => ({
  lead: v.lead.map((e) => e.market.info.key),
  others: v.others.flatMap((f) => f.markets.map((e) => e.market.info.key)),
});

describe("the order", () => {
  test("the main three first; the others by family, each market once", () => {
    const v = keys(bookView(book, { sides }));
    expect(v.lead).toEqual(["result.1x2", "goals.total", "goals.btts"]);
    expect(v.others).toContain("corners.total");
    // «Quién gana» of the first half is not the match's: it stays in its family
    const halves = bookView(book, { sides }).others.find((f) => f.family === "goals_half");
    expect(halves?.markets.map((e) => e.market.period)).not.toContain("FT");
  });

  test("the market the reader came from goes before them", () => {
    expect(keys(bookView(book, { market: "corners.total", sides })).lead).toEqual([
      "corners.total",
      "result.1x2",
      "goals.total",
      "goals.btts",
    ]);
    expect(keys(bookView(book, { market: "goals.btts", sides })).lead).toEqual([
      "goals.btts",
      "result.1x2",
      "goals.total",
    ]);
    expect(keys(bookView(book, { market: "nope", sides })).lead).toHaveLength(3);
  });

  test("a match without a book has nothing to order", () => {
    expect(bookView(undefined)).toEqual({ lead: [], others: [] });
  });
});

describe("the search", () => {
  const found = (q: string) => {
    const v = bookView(book, { q, sides });
    return [...v.lead, ...v.others.flatMap((f) => f.markets)];
  };

  test("a market by its name, its family or the other words it goes by, without accents", () => {
    expect(found("corners").every((e) => e.market.info.family === "corners")).toBe(true);
    expect(found("corners").length).toBeGreaterThan(0);
    expect(found("goleador").map((e) => e.market.info.key)).toContain("player.anytime_scorer");
    expect(found("goleador").every((e) => e.only === null)).toBe(true);
  });

  test("a player brings the markets he is in, with him alone", () => {
    const hits = found("welbeck");
    expect(hits.length).toBeGreaterThan(0);
    for (const e of hits) {
      expect(e.only).not.toBeNull();
      expect([...(e.only ?? [])].every((k) => /welbeck/i.test(k))).toBe(true);
    }
  });

  test("nothing by that name: nothing", () => {
    expect(found("zzzz")).toEqual([]);
  });
});

describe("the line a market opens at", () => {
  const goals = book.families.flatMap((f) => f.markets).find((m) => m.info.key === "goals.total")!;

  test("2.5 goals, as in the list; the one asked for; and its own when that one is gone", () => {
    expect(Number(lineAt(goals, null)?.line)).toBe(2.5);
    expect(Number(lineAt(goals, "3.5")?.line)).toBe(3.5);
    expect(lineAt(goals, "77")?.line).toBe(goals.main_line);
    expect(lineAt({ ...goals, lines: [] }, null)).toBeNull();
  });
});
