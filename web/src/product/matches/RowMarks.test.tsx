/// <reference types="bun" />
/**
 * The list's reading of PrediGol's forecast (contract IA-231; UX-508): each team with its chance of winning, a likely draw said under
 * them, and the «Pick» mark. A whole forecast of a match still to be played, nothing otherwise.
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
  const link = (out: string) =>
    out.match(/<a\b[^>]*data-testid="match-row"[\s\S]*?<\/a>/)?.[0] ?? "";
  /** The two numbers at the right of the teams, home first, and which of them is the likelier side. */
  const chances = (out: string) =>
    [...out.matchAll(/data-testid="chance" data-top="(true|false)"[^>]*>([^<]*)</g)].map(
      (m) => `${(m[2] ?? "").replace(/\u00a0/g, " ")}${m[1] === "true" ? " *" : ""}`,
    );

  test("each team with its chance of winning, the likelier one in bold; read whole by a screen reader", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({ forecast: FORECAST })} />);
    expect(chances(out)).toEqual(["56 % *", "20 %"]);
    const row = link(out);
    expect(row).toContain('data-testid="row-forecast" data-top="home"');
    expect(row.replace(/\u00a0/g, " ")).toContain(
      "Probabilidades: Real Betis 56 %, Empate 24 %, Sevilla 20 %. Más probable: Real Betis (56 %)",
    );
    // the numbers are for the eye: the sentence says them
    expect(row).toMatch(/aria-hidden="true" data-testid="chance"/);
    const away = await html(
      <MatchRow
        item={item({ forecast: { ...FORECAST, home: "0.2", draw: "0.25", away: "0.55" } })}
      />,
    );
    expect(chances(away)).toEqual(["20 %", "55 % *"]);
  });

  test("a draw the likeliest of the three: neither team in bold, and it is said under them", async () => {
    setLocale("es");
    const out = await html(
      <MatchRow
        item={item({ forecast: { ...FORECAST, home: "0.3", draw: "0.4", away: "0.3" } })}
      />,
    );
    expect(chances(out)).toEqual(["30 %", "30 %"]);
    expect(out).toMatch(/data-testid="match-likely-draw"[^>]*>Empate 40/);
    const clear = await html(<MatchRow item={item({ forecast: FORECAST })} />);
    expect(clear).not.toContain("match-likely-draw");
  });

  test("once it is played, the goals are where the chances were", async () => {
    const score = { home: 2, away: 1, pen_home: null, pen_away: null } as MatchSummary["score"];
    const out = await html(<MatchRow item={item({ forecast: FORECAST, score }, "finished")} />);
    expect(chances(out)).toEqual([]);
    expect(out).not.toContain("row-forecast");
    expect(out).toContain("Final");
  });

  test("the «Pick» mark is under the teams, inside the one link of the row", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({ forecast: FORECAST, has_pick: true })} />);
    expect(out.match(/<a\b/g)).toHaveLength(1);
    expect(link(out)).toContain('data-testid="match-pick"');
    expect(out).toContain(">Pick<");
    expect(await html(<MatchRow item={item({ forecast: FORECAST })} />)).not.toContain(
      'data-testid="match-pick"',
    );
  });

  test("a preliminary one says so with «≈» and in words", async () => {
    setLocale("es");
    const out = await html(
      <MatchRow item={item({ forecast: { ...FORECAST, calibration: "UNCALIBRATED" } })} />,
    );
    expect(out).toContain('data-preliminary="true"');
    expect(chances(out)).toEqual(["≈ 56 % *", "≈ 20 %"]);
    expect(out).toContain("Estimación preliminar");
  });

  test("without forecast and without pick: the teams and the hour, nothing else", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item({})} />);
    expect(out).not.toContain("row-forecast");
    expect(out).not.toContain("match-pick");
    expect(chances(out)).toEqual([]);
  });

  test("in English", async () => {
    setLocale("en");
    const out = await html(<MatchRow item={item({ forecast: FORECAST, has_pick: true })} />);
    expect(out).toContain("Chances: Real Betis 56");
    expect(out).toContain("Most likely: Real Betis (56");
    expect(out).toContain(">Pick<");
  });
});
