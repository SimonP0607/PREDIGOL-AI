/// <reference types="bun" />
/**
 * «Estadísticas del partido» (UX-505): one card with the match's figures, the ones a reader looks for first and the rest one tap away,
 * and - where the competition brings them (plan PM, PM-10-03; FE-010) - a choice of half at the top instead of a second card with the
 * same bars. A figure nobody recorded is a «—», never a zero, and the halves that do not add up to the match say so.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { MatchPeriodStats } from "@/lib/api/v1/types_period_stats";
import { setLocale } from "@/lib/i18n";
import { phaseCtx, renderPage } from "../phaseFixtures";
import { MatchStats } from "./MatchStats";
import { halvesAddUp, periodRows, periodsWithRows } from "./periods";

afterEach(() => setLocale("es"));

const DATA: MatchPeriodStats = {
  fixture_id: 9001,
  built: ["shots", "corners"],
  asked: 12,
  as_of: "2026-11-24T20:00:00Z",
  source: "api-football",
  periods: [
    {
      period: "total",
      figures: [
        { key: "shots", home: 11, away: 7 },
        { key: "corners", home: 7, away: 3 },
      ],
    },
    {
      period: "1h",
      figures: [
        { key: "shots", home: 6, away: 4 },
        { key: "corners", home: null, away: 2 },
      ],
    },
    {
      period: "2h",
      figures: [
        { key: "shots", home: 5, away: 3 },
        { key: "corners", home: 3, away: 1 },
      ],
    },
  ],
};

describe("the rows of each half", () => {
  test("each period gives its rows under the Match Center's keys, a missing side stays null", () => {
    expect(periodRows(DATA, "total").map((r) => [r.key, r.home, r.away])).toEqual([
      ["shots", 11, 7],
      ["corners", 7, 3],
    ]);
    const first = periodRows(DATA, "1h").find((r) => r.key === "corners");
    expect(first?.home).toBeNull();
    expect(first?.away).toBe(2);
    expect(periodsWithRows(DATA)).toEqual(["total", "1h", "2h"]);
  });

  test("a statistic with both sides missing is left out, a period without rows is not offered", () => {
    const thin: MatchPeriodStats = {
      ...DATA,
      periods: [
        { period: "total", figures: [{ key: "shots", home: 1, away: 2 }] },
        { period: "1h", figures: [{ key: "shots", home: null, away: null }] },
      ],
    };
    expect(periodRows(thin, "1h")).toEqual([]);
    expect(periodsWithRows(thin)).toEqual(["total"]);
  });

  test("the halves add up to the match, and a figure that does not is detected", () => {
    expect(halvesAddUp(DATA)).toBe(true);
    const off: MatchPeriodStats = {
      ...DATA,
      periods: DATA.periods.map((p) =>
        p.period === "total"
          ? { ...p, figures: [{ key: "shots", home: 12, away: 7 }, ...p.figures.slice(1)] }
          : p,
      ),
    };
    expect(halvesAddUp(off)).toBe(false);
  });
});

describe("the card", () => {
  const page = (phase: "live" | "finished", halves: MatchPeriodStats | null, on = true) =>
    renderPage(<MatchStats ctx={phaseCtx(phase)} />, (client) => {
      client.setQueryData(["auth", "me"], { id: 1, role: "USER", match_halves: on });
      if (halves)
        client.setQueryData(["v1", "match-period-stats", "9001"], {
          status: "ok",
          data: halves,
          reason: null,
          meta: {},
        });
    });

  test("the figures of the match, each once, under the two names", async () => {
    const html = await page("finished", null);
    expect(html).toContain("Estadísticas del partido");
    expect(html).toContain('data-testid="match-stats" data-period="total"');
    for (const word of ["Cordillera", "Altiplano", "Posesión", "Tiros totales", "Córners"])
      expect(html).toContain(word);
    expect(html.split("Tiros totales")).toHaveLength(2);
    expect(html).not.toContain('data-testid="match-periods-switch"');
  });

  test("with the halves, one choice at the top: the match first", async () => {
    const html = await page("finished", DATA);
    expect(html).toContain('data-testid="match-periods-switch"');
    for (const word of ["Partido", "1.er tiempo", "2.º tiempo"]) expect(html).toContain(word);
    expect(html).toMatch(/aria-checked="true"[^>]*data-testid="match-periods-switch-total"/);
    expect(html.split("Tiros totales")).toHaveLength(2);
  });

  test("no choice while it is played, with the switch off, or with one half missing", async () => {
    const first = { ...DATA, periods: DATA.periods.filter((p) => p.period !== "2h") };
    for (const html of [
      await page("live", DATA),
      await page("finished", DATA, false),
      await page("finished", first),
    ])
      expect(html).not.toContain('data-testid="match-periods-switch"');
  });

  test("the rest of the figures wait behind a button that says how many there are", async () => {
    const ctx = phaseCtx("finished");
    const section = ctx.center.data?.statistics;
    if (section?.status !== "ok") throw new Error("no statistics in the fixture");
    const lines = section.data.map((l) => ({ ...l, offsides: 2, passes: 400, saves: 3 }));
    const full = {
      ...ctx,
      center: {
        ...ctx.center,
        data: { ...ctx.center.data, statistics: { ...section, data: lines } },
      },
    } as typeof ctx;
    const html = await renderPage(<MatchStats ctx={full} />);
    expect(html).toMatch(/data-testid="match-stats-all"/);
    expect(html).toMatch(/Ver las \d+ estadísticas/);
    expect(html).not.toContain("Fueras de lugar");
  });

  test("in English", async () => {
    setLocale("en");
    const html = await page("finished", DATA);
    expect(html).toContain("Match stats");
    expect(html).toContain("1st half");
  });
});
