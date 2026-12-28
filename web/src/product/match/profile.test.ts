/// <reference types="bun" />
import { afterAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { profileText, toldMetrics } from "./profile";

describe("pre-match profile figures (REVIEW point 5)", () => {
  afterAll(() => setLocale("es"));

  test("a count reads as the example: 8 (100 %)", () => {
    setLocale("es");
    expect(
      profileText({ key: "wins", kind: "count" }, { value: "1.0000", count: 8, n: 8 }),
    ).toMatch(/^8 \(100\s?%\)$/);
  });

  test("an average with two decimals; possession as a share", () => {
    setLocale("es");
    expect(profileText({ key: "corners", kind: "average" }, { value: "7.2500", n: 8 })).toBe(
      "7,25",
    );
    expect(profileText({ key: "possession", kind: "average" }, { value: "55.5000", n: 4 })).toMatch(
      /^56\s?%$/,
    );
  });

  test("penalties as scored/taken", () => {
    expect(
      profileText({ key: "penalties", kind: "ratio" }, { value: null, count: 5, total: 7, n: 8 }),
    ).toBe("5/7");
  });

  test("a figure neither team has is not a row; with one of the two, it is (UX-557)", () => {
    const m = (key: string, home: number, away: number) => ({
      key,
      kind: "average" as const,
      home: { value: home ? "4.0000" : null, n: home },
      away: { value: away ? "3.0000" : null, n: away },
    });
    const rows = [m("goals_for", 10, 10), m("xg_for", 0, 0), m("shots", 1, 0)];
    const told = (home_matches: number, away_matches: number) =>
      toldMetrics({ metrics: rows, home_matches, away_matches } as never).map((x) => x.key);
    expect(told(2, 2)).toEqual(["goals_for", "shots"]);
    // one match of the ten that the block names is not how a team arrives (UX-559)
    expect(told(10, 10)).toEqual(["goals_for"]);
  });

  test("no match with the data is no figure - never a zero", () => {
    expect(profileText({ key: "xg_for", kind: "average" }, { value: null, n: 0 })).toBeNull();
    expect(
      profileText({ key: "penalties", kind: "ratio" }, { value: null, count: 0, total: 0, n: 0 }),
    ).toBeNull();
  });
});
