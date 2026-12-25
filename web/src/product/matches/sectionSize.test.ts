/// <reference types="bun" />
/** The height a competition keeps before it is drawn (UX-489): what its rows take, or the one it had when the reader left. */
import { describe, expect, test } from "bun:test";
import type { MatchItem } from "./model";
import { keepSizes, keptSizes, sectionSize, sizeStyle } from "./sectionSize";

function row(over: { bookmakers?: number; decides?: string } = {}): MatchItem {
  return {
    group: "scheduled",
    live: null,
    match: {
      id: 1,
      competition: { id: 140, name: "La Liga", provider_league_id: 140 },
      home: { id: 1, name: "Getafe", provider_team_id: 546 },
      away: { id: 2, name: "Alavés", provider_team_id: 542 },
      round: null,
      round_name: over.decides ? { decides: over.decides } : null,
      score: null,
      odds: { bookmakers: over.bookmakers ?? 0 },
    },
  } as unknown as MatchItem;
}

const on = { more: false, folded: false };

describe("the height of a competition that is not drawn yet", () => {
  test("its header and a row for each match; folded, the header alone", () => {
    expect(sectionSize([row(), row()], { ...on, phone: false })).toBe(45 + 2 * 67);
    expect(sectionSize([row(), row()], { ...on, phone: true })).toBe(45 + 2 * 71);
    expect(sectionSize([row(), row()], { more: true, folded: false, phone: false })).toBe(
      45 + 2 * 67 + 45,
    );
    expect(sectionSize([row()], { more: true, folded: true, phone: true })).toBe(45);
  });

  test("on a phone the bookmakers go under the names: a line more, and only there", () => {
    const priced = row({ bookmakers: 8 });
    expect(sectionSize([priced], { ...on, phone: true })).toBe(45 + 71 + 28);
    expect(sectionSize([priced], { ...on, phone: false })).toBe(45 + 67);
  });

  test("the class reads two heights, and the one it had when there is one", () => {
    expect(sizeStyle([row()], on, undefined)).toEqual({
      "--size": "116px",
      "--size-sm": "112px",
    } as never);
    expect(sizeStyle([row()], on, 301)).toEqual({
      "--size": "301px",
      "--size-sm": "301px",
    } as never);
  });

  test("the heights are for the same day and the same filters: another list measures its own", () => {
    keepSizes("hoy", new Map([[140, 301]]));
    expect(keptSizes("hoy").get(140)).toBe(301);
    expect(keptSizes("mañana").size).toBe(0);
  });
});
