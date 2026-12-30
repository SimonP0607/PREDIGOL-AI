/// <reference types="bun" />
/** The height a competition keeps before it is drawn (UX-489): what its rows take, or the one it had when the reader left. */
import { describe, expect, test } from "bun:test";
import type { MatchItem } from "./model";
import { keepSizes, keptSizes, sectionSize, sizeStyle } from "./sectionSize";

function row(over: { decides?: string; pick?: boolean } = {}): MatchItem {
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
      odds: { bookmakers: 8 },
      has_pick: over.pick ?? false,
    },
  } as unknown as MatchItem;
}

const on = { more: false, folded: false };

describe("the height of a competition that is not drawn yet", () => {
  test("its header and a row for each match; closed, the header alone", () => {
    expect(sectionSize([row(), row()], on)).toBe(45 + 2 * 67);
    expect(sectionSize([row(), row()], { more: true, folded: false })).toBe(45 + 2 * 67 + 45);
    expect(sectionSize([row()], { more: true, folded: true })).toBe(45);
  });

  test("a line more when something is said under the teams", () => {
    expect(sectionSize([row({ decides: "title" })], on)).toBe(45 + 67 + 24);
    expect(sectionSize([row({ pick: true })], on)).toBe(45 + 67 + 24);
  });

  test("and another with the reader's houses that have it", () => {
    const places = new Map([[1, []]]);
    expect(sectionSize([row(), row({ pick: true })], on, places)).toBe(45 + 2 * 67 + 24 + 2 * 24);
    expect(sizeStyle([row()], on, undefined, places)).toEqual({ "--size": "136px" } as never);
  });

  test("the class reads the height, and the one it had when there is one", () => {
    expect(sizeStyle([row()], on, undefined)).toEqual({ "--size": "112px" } as never);
    expect(sizeStyle([row()], on, 301)).toEqual({ "--size": "301px" } as never);
  });

  test("the heights are for the same day and the same filters: another list measures its own", () => {
    keepSizes("hoy", new Map([[140, 301]]));
    expect(keptSizes("hoy").get(140)).toBe(301);
    expect(keptSizes("mañana").size).toBe(0);
  });
});
