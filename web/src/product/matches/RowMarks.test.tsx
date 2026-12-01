/// <reference types="bun" />
/**
 * The list's reading of PrediGol's forecast (lámina P01, UX-254; contract IA-231): the 1·X·2 bar, the most probable
 * outcome's percent and the «Pick» mark. A whole forecast of a match still to be played, nothing otherwise.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { ListForecast, MatchSummary } from "@/lib/api/v1/types";
import { setLocale } from "@/lib/i18n";
import { MatchRow } from "./MatchRow";
import type { MatchItem } from "./model";
import { rowForecast, rowHasPick } from "./rowForecast";

afterAll(() => setLocale("es"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/matches"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const FORECAST: ListForecast = {
  home: "0.5600",
  draw: "0.2400",
  away: "0.2000",
  calibration: "CALIBRATED",
  known_at: "2026-11-07T08:00:00Z",
};

function item(
  extra: Partial<MatchSummary> = {},
  group: MatchItem["group"] = "scheduled",
): MatchItem {
  return {
    group,
    live: null,
    match: {
      id: 70,
      provider_fixture_id: 70,
      kickoff_at: "2026-11-07T18:00:00Z",
      status_short: "NS",
      status_group: "scheduled",
      round: null,
      competition: { id: 140, name: "La Liga", country: "Spain" },
      home: { id: 1, name: "Real Betis", provider_team_id: 543 },
      away: { id: 2, name: "Sevilla", provider_team_id: 536 },
      score: null,
      odds: {
        snapshots: 3,
        bookmakers: 0,
        markets: 5,
        first_captured_at: null,
        last_captured_at: null,
        near_close_snapshots: 0,
      },
      predictions: 0,
      awaiting_result: false,
      ...extra,
    } as unknown as MatchSummary,
  };
}

describe("rowForecast: only a whole forecast of a match still to be played", () => {
  test("the most probable outcome and its whole percent; a tie keeps home, draw, away", () => {
    const f = rowForecast(item({ forecast: FORECAST }));
    expect(f).toMatchObject({ top: "home", topPercent: 56, preliminary: false });
    const tie = rowForecast(
      item({ forecast: { ...FORECAST, home: "0.3", draw: "0.4", away: "0.3" } }),
    );
    expect(tie?.top).toBe("draw");
    const away = rowForecast(
      item({ forecast: { ...FORECAST, home: "0.2", draw: "0.25", away: "0.55" } }),
    );
    expect(away).toMatchObject({ top: "away", topPercent: 55 });
  });

  test("UNCALIBRATED is preliminary; none, incomplete or not summing to one: nothing", () => {
    expect(
      rowForecast(item({ forecast: { ...FORECAST, calibration: "UNCALIBRATED" } }))?.preliminary,
    ).toBe(true);
    expect(rowForecast(item({}))).toBeNull();
    expect(rowForecast(item({ forecast: null }))).toBeNull();
    expect(rowForecast(item({ forecast: { ...FORECAST, away: "" } }))).toBeNull();
    expect(rowForecast(item({ forecast: { ...FORECAST, away: "abc" } }))).toBeNull();
    expect(rowForecast(item({ forecast: { ...FORECAST, away: "0.4" } }))).toBeNull();
    expect(rowForecast(item({ forecast: { ...FORECAST, home: "-0.1", away: "0.86" } }))).toBeNull();
  });

  test("not of a match in play, over, postponed or awaiting its result", () => {
    for (const g of ["live", "finished", "postponed", "cancelled", "awaiting"] as const) {
      expect(rowForecast(item({ forecast: FORECAST }, g))).toBeNull();
    }
  });
});

describe("rowHasPick", () => {
  test("a match still to be played or in play with has_pick; never a finished or postponed one; absent is no pick", () => {
    expect(rowHasPick(item({ has_pick: true }))).toBe(true);
    expect(rowHasPick(item({ has_pick: true }, "live"))).toBe(true);
    expect(rowHasPick(item({ has_pick: true }, "finished"))).toBe(false);
    expect(rowHasPick(item({ has_pick: true }, "postponed"))).toBe(false);
    expect(rowHasPick(item({ has_pick: false }))).toBe(false);
    expect(rowHasPick(item({}))).toBe(false);
  });
});

describe("the row", () => {
  test("the bar sits under the teams inside the row's link, decorative, with its words read", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({ forecast: FORECAST })} />);
    const link = out.match(/<a\b[^>]*data-testid="match-row"[\s\S]*?<\/a>/)?.[0] ?? "";
    expect(link).toContain('data-testid="row-forecast"');
    expect(link).toContain('data-top="home"');
    expect(link).toContain("Local 56");
    expect(link).toContain("Más probable: Real Betis (56");
    // the three widths add to the whole bar
    const widths = [...link.matchAll(/style="width:([\d.]+)%"/g)].map((m) => Number(m[1]));
    expect(widths).toHaveLength(3);
    expect(widths.reduce((a, b) => a + b, 0)).toBeGreaterThan(99.8);
    expect(widths.reduce((a, b) => a + b, 0)).toBeLessThan(100.2);
    // the bar itself is aria-hidden: a screen reader gets the words, not three coloured boxes
    expect(link).toContain('aria-hidden="true" class="mt-1 flex h-[5px]');
  });

  test("the percent and the «Pick» mark are beside the row's link, never inside it", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({ forecast: FORECAST, has_pick: true })} />);
    const link = out.match(/<a\b[^>]*data-testid="match-row"[\s\S]*?<\/a>/)?.[0] ?? "";
    expect(link).not.toContain('data-testid="match-pick"');
    expect(link).not.toContain('data-testid="match-top-percent"');
    expect(out).toContain('data-testid="match-pick"');
    expect(out).toContain(">Pick<");
    expect(out).toContain('data-testid="match-top-percent"');
    expect(out).toContain("text-gold-strong");
  });

  test("no pick: the percent in the soft colour and no mark; preliminary says so with «≈» and in words", async () => {
    setLocale("es");
    const plain = await html(<MatchRow item={item({ forecast: FORECAST })} />);
    expect(plain).not.toContain('data-testid="match-pick"');
    expect(plain).toContain("text-foreground-soft");
    const prelim = await html(
      <MatchRow item={item({ forecast: { ...FORECAST, calibration: "UNCALIBRATED" } })} />,
    );
    expect(prelim).toContain('data-preliminary="true"');
    expect(prelim).toContain("≈ ");
    expect(prelim).toContain("Estimación preliminar");
  });

  test("without forecast and without pick the row is what it was: no bar, no mark", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({})} />);
    expect(out).not.toContain("row-forecast");
    expect(out).not.toContain("match-pick");
    expect(out).not.toContain("match-top-percent");
  });

  test("in English", async () => {
    setLocale("en");
    const out = await html(<MatchRow item={item({ forecast: FORECAST, has_pick: true })} />);
    expect(out).toContain("Home 56");
    expect(out).toContain("Most likely: Real Betis (56");
    expect(out).toContain(">Pick<");
  });
});
