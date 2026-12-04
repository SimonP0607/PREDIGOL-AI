/// <reference types="bun" />
/**
 * «Partidos de hoy» is the reader's own day (second audit, Inicio): GET /today sends the last 48 hours and the next 36, and the
 * block keeps the ones of today in the reader's zone - a match still in play from the night before included, a stale one not.
 */
import { describe, expect, test } from "bun:test";
import type { TodayMatch } from "@/lib/api/v1/types_today";
import { ofToday } from "./TodayMatches";

const TZ = "America/Bogota";
/** Saturday 24 October 2026, 15:00 in Bogotá (20:00 UTC). */
const NOW = Date.parse("2026-10-24T20:00:00Z");
const H = 3_600_000;

let next = 1;
function m(at: number, over: Partial<TodayMatch> = {}): TodayMatch {
  const id = next++;
  return {
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    goals_home: null,
    goals_away: null,
    competition: { id: 1, name: "Liga", country: "Colombia", logo_url: null, flag_url: null },
    home: { id: 10 + id, name: `Local ${id}`, logo_url: null },
    away: { id: 100 + id, name: `Visita ${id}`, logo_url: null },
    suggested: true,
    forecast: null,
    headline: null,
    context: [],
    has_reading: false,
    ...over,
  } as TodayMatch;
}

describe("ofToday", () => {
  test("keeps today's matches and drops yesterday's and tomorrow's", () => {
    const today = m(NOW + 2 * H);
    const yesterday = m(NOW - 24 * H, { status_group: "finished", status: "FT" });
    const tomorrow = m(NOW + 20 * H);
    expect(ofToday([yesterday, today, tomorrow], TZ, NOW).map((x) => x.fixture_id)).toEqual([
      today.fixture_id,
    ]);
  });

  test("the day is the reader's: 23:30 in Bogotá is still today, 00:30 the next day is not", () => {
    const late = m(Date.parse("2026-10-25T04:30:00Z")); // 23:30 on the 24th in Bogotá
    const after = m(Date.parse("2026-10-25T05:30:00Z")); // 00:30 on the 25th
    expect(ofToday([late, after], TZ, NOW).map((x) => x.fixture_id)).toEqual([late.fixture_id]);
  });

  test("a match in play since last night stays; a stale live row from days ago does not", () => {
    const night = Date.parse("2026-10-24T04:30:00Z"); // 23:30 on the 23rd in Bogotá
    const now = Date.parse("2026-10-24T06:00:00Z"); // 01:00 on the 24th in Bogotá
    const live = m(night, { status_group: "live", status: "2H", elapsed: 80 });
    const stale = m(night - 72 * H, { status_group: "live", status: "2H", elapsed: 80 });
    expect(ofToday([live, stale], TZ, now).map((x) => x.fixture_id)).toEqual([live.fixture_id]);
  });
});
