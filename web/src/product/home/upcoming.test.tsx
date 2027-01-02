/// <reference types="bun" />
/**
 * «Próximos partidos» (UX-506): one list from what GET /home and GET /today already say - the matches with something at stake, the leagues most
 * followed in Colombia and, on a thin day, the rest of the board with a forecast -, each match once, in kick-off order, none of the ones
 * the reader's own block shows. Rendered: the day is said once, over its matches; a row says its hour, its forecast as the API gives
 * it - labelled when it is not calibrated - and what is at stake in one sentence.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { LiveApiError } from "@/lib/api/v1/client";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { HomeAtStake } from "@/lib/api/v1/types_product";
import type { Today, TodayMatch } from "@/lib/api/v1/types_today";
import type { TodayQuery } from "./TodayBlocks";
import { TodayRow } from "./TodayRow";
import { UpcomingBlock } from "./UpcomingBlock";
import { byDay, upcoming, UPCOMING_MAX, UPCOMING_MIN, UPCOMING_PHONE } from "./upcoming";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

function text(markup: string): string {
  return markup
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Saturday 26 December 2026, 11:35 in Bogotá. */
const NOW = Date.parse("2026-12-26T16:35:00Z");
const MIN = 60_000;
const H = 60 * MIN;
const NONE: ReadonlySet<number> = new Set();

const badge = (id: number, name: string) => ({ id, name, logo_url: null });
const league = (name: string) => ({
  id: 1,
  name,
  country: "Colombia",
  logo_url: null,
  flag_url: null,
});

function m(id: number, at: number, over: Partial<TodayMatch> = {}): TodayMatch {
  return {
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    goals_home: null,
    goals_away: null,
    competition: league("Liga BetPlay"),
    home: badge(10 + id, `Local ${id}`),
    away: badge(100 + id, `Visita ${id}`),
    suggested: false,
    forecast: null,
    headline: null,
    has_reading: false,
    context: [],
    ...over,
  };
}

const board = (matches: TodayMatch[]) => ({ matches: { data: matches } }) as unknown as Today;

function stake(id: number, at: number, reason: HomeAtStake["reason"]): HomeAtStake {
  return {
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    competition: league("Copa"),
    home: badge(10 + id, `Local ${id}`),
    away: badge(100 + id, `Visita ${id}`),
    reason,
  };
}
const FINAL: HomeAtStake["reason"] = { code: "final", params: {} };
const forecast = { outcome: "home" as const, probability: "0.5230", calibrated: true };
const ids = (rows: ReturnType<typeof upcoming>) => rows.map((x) => x.match.fixture_id);

describe("upcoming: which matches", () => {
  test("a match at stake and suggested is one row: the board's forecast with the sentence of what is at stake", () => {
    const rows = upcoming(
      [stake(1, NOW + 2 * H, FINAL)],
      board([m(1, NOW + 2 * H, { suggested: true, forecast })]),
      NONE,
      NOW,
    );
    expect(rows).toHaveLength(1);
    expect(rows[0]?.match.forecast).toEqual(forecast);
    expect(rows[0]?.stakes).toBe("Es una final.");
  });

  test("in kick-off order, whatever brought each one", () => {
    const rows = upcoming(
      [stake(1, NOW + 9 * H, FINAL)],
      board([
        m(1, NOW + 9 * H),
        m(2, NOW + 3 * H, { suggested: true }),
        m(3, NOW + 5 * H, { forecast }),
      ]),
      NONE,
      NOW,
    );
    expect(ids(rows)).toEqual([2, 3, 1]);
  });

  test("only what is still to come: not one in play, over, postponed or that should have begun", () => {
    const rows = upcoming(
      [stake(1, NOW - MIN, FINAL)],
      board([
        m(1, NOW - MIN),
        m(2, NOW - H, { suggested: true, status_group: "live", status: "1H" }),
        m(3, NOW - 4 * H, { suggested: true, status_group: "finished", status: "FT" }),
        m(4, NOW + 4 * H, { suggested: true, status_group: "postponed", status: "PST" }),
        m(5, NOW + 5 * H, { suggested: true }),
      ]),
      NONE,
      NOW,
    );
    expect(ids(rows)).toEqual([5]);
  });

  test("the ones «Tus partidos» shows are not said again", () => {
    const all = board([m(1, NOW + H, { suggested: true }), m(2, NOW + 2 * H, { suggested: true })]);
    expect(ids(upcoming([], all, new Set([1]), NOW))).toEqual([2]);
    expect(ids(upcoming([stake(1, NOW + H, FINAL)], all, new Set([1]), NOW))).toEqual([2]);
  });

  test("never more than the list holds; the ones at stake are never the ones left out", () => {
    const many = Array.from({ length: 12 }, (_, i) =>
      m(20 + i, NOW + (i + 1) * MIN * 10, { suggested: true }),
    );
    const last = stake(1, NOW + 30 * H, FINAL);
    const rows = upcoming([last], board([...many, m(1, NOW + 30 * H)]), NONE, NOW);
    expect(rows).toHaveLength(UPCOMING_MAX);
    expect(ids(rows).at(-1)).toBe(1);
  });

  test("a thin day is filled with the rest of the board that has a forecast - up to the least, never to the whole", () => {
    const rest = Array.from({ length: 9 }, (_, i) => m(30 + i, NOW + (i + 1) * H, { forecast }));
    const bare = m(50, NOW + MIN);
    const rows = upcoming([], board([bare, ...rest]), NONE, NOW);
    expect(rows).toHaveLength(UPCOMING_MIN);
    expect(ids(rows)).not.toContain(50);
  });

  test("the board could not be read: the ones at stake show, with no forecast and none made up", () => {
    const rows = upcoming([stake(1, NOW + H, FINAL)], undefined, NONE, NOW);
    expect(rows[0]?.match).toMatchObject({ fixture_id: 1, forecast: null, headline: null });
    expect(rows[0]).toMatchObject({ stakes: "Es una final.", known: false });
  });

  test("the sentence is only of what is at stake: a line of form or of the ground is not one", () => {
    const line = (code: string, params: Record<string, string | number>) => ({
      code,
      params,
      ref: "packet:x",
    });
    const rows = upcoming(
      [],
      board([
        m(1, NOW + H, {
          suggested: true,
          headline: line("stakes_pressure", { side: "home", team: "Local 1", pressure: "title" }),
        }),
        m(2, NOW + 2 * H, { suggested: true, headline: line("match_kind", { kind: "derby" }) }),
      ]),
      NONE,
      NOW,
    );
    expect(rows[0]?.stakes).toContain("Local 1");
    expect(rows[1]?.stakes).toBeNull();
  });
});

describe("byDay", () => {
  test("the reader's own days, with where each one starts in the whole list", () => {
    const rows = upcoming(
      [],
      board([
        m(1, NOW + H, { suggested: true }),
        m(2, NOW + 11 * H, { suggested: true }), // 22:35 the same day in Bogotá
        m(3, NOW + 13 * H, { suggested: true }), // 00:35 on Sunday
      ]),
      NONE,
      NOW,
    );
    expect(byDay(rows, "America/Bogota").map((d) => [d.key, d.from, d.rows.length])).toEqual([
      ["2026-12-26", 0, 2],
      ["2026-12-27", 2, 1],
    ]);
    // the same matches, read in Madrid: only the first one is still Saturday
    expect(byDay(rows, "Europe/Madrid").map((d) => d.rows.length)).toEqual([1, 2]);
  });
});

describe("UpcomingBlock", () => {
  const draw = (rows: ReturnType<typeof upcoming>, query: TodayQuery | null = null) =>
    html(<UpcomingBlock rows={rows} now={NOW} query={query} />);
  const list = (markup: string) =>
    markup.slice(
      markup.indexOf('data-testid="upcoming-list"'),
      markup.indexOf('data-testid="upcoming-table"'),
    );
  const table = (markup: string) => markup.slice(markup.indexOf('data-testid="upcoming-table"'));

  test("with nothing to show it is out of the page", async () => {
    expect(await draw([])).toBe("");
  });

  test("the day once over its matches, each to its match; on a phone and in the table the same ones", async () => {
    const markup = await draw(
      upcoming(
        [stake(1, NOW + 25 * MIN, FINAL)],
        board([
          m(1, NOW + 25 * MIN, { forecast }),
          m(2, NOW + 4 * H, { suggested: true }),
          m(3, NOW + 22 * H, { suggested: true }),
        ]),
        NONE,
        NOW,
      ),
    );
    for (const part of [list(markup), table(markup)]) {
      const page = text(part);
      expect(page.match(/Hoy/g)).toHaveLength(1);
      expect(page.match(/Mañana/g)).toHaveLength(1);
      expect(page.indexOf("Mañana")).toBeGreaterThan(page.indexOf("Visita 2"));
      expect([...part.matchAll(/data-fixture="(\d+)"/g)].map((x) => x[1])).toEqual(["1", "2", "3"]);
      expect(page).toContain("en 25 min");
      expect(page).toContain("Es una final.");
      expect(page).toContain("52 %");
    }
    expect(text(list(markup))).toContain("Pronóstico: gana Local 1");
    expect(text(table(markup))).toContain("gana Local 1");
    expect(markup).toContain('href="/matches"');
  });

  test("a match without a forecast says so in the table's column and nothing in the list", async () => {
    const markup = await draw(upcoming([], board([m(1, NOW + H, { suggested: true })]), NONE, NOW));
    expect(text(table(markup))).toContain("Sin pronóstico todavía");
    expect(text(list(markup))).not.toContain("ronóstico");
  });

  test("its day has not been read: the column stays empty, it is not «no forecast»", async () => {
    const markup = await draw(upcoming([stake(1, NOW + H, FINAL)], undefined, NONE, NOW));
    expect(text(table(markup))).toContain("Es una final.");
    expect(text(table(markup))).not.toContain("Sin pronóstico");
  });

  test("/today still being read, or not read at all: said here, never as a day without matches", async () => {
    const state = (over: Record<string, unknown>) =>
      ({ isPending: false, isError: false, refetch: () => null, ...over }) as unknown as TodayQuery;
    const reading = await draw([], state({ isPending: true }));
    expect(reading).toContain('aria-busy="true"');
    const error = new LiveApiError("down", 503, "unavailable", "req-5");
    const failed = await draw([], state({ isError: true, error }));
    expect(text(failed)).toContain("req-5");
    // read, and nothing to show: out of the page
    expect(await draw([], state({ data: {} }))).toBe("");
    // a refresh that failed keeps the rows, with its small notice
    const rows = upcoming([], board([m(1, NOW + H, { suggested: true })]), NONE, NOW);
    const stale = await draw(rows, state({ isError: true, error, data: {} }));
    expect(stale).toContain('data-testid="stale-note"');
    expect(stale).not.toContain('role="alert"');
  });

  test("a figure that is not calibrated wears its label in both", async () => {
    const raw = { ...forecast, outcome: "draw" as const, calibrated: false };
    const markup = await draw(
      upcoming([], board([m(1, NOW + H, { suggested: true, forecast: raw })]), NONE, NOW),
    );
    expect(list(markup)).toContain('data-testid="today-uncalibrated"');
    expect(text(table(markup))).toMatch(/52 % empate · /);
  });

  test("a phone keeps the first ones and a button opens the rest, which are in the page already", async () => {
    const all = Array.from({ length: UPCOMING_MAX }, (_, i) =>
      m(i + 1, NOW + (i + 1) * H, { suggested: true }),
    );
    const markup = await draw(upcoming([], board(all), NONE, NOW));
    expect(list(markup).match(/<li class="max-sm:hidden"/g)).toHaveLength(
      UPCOMING_MAX - UPCOMING_PHONE,
    );
    expect(text(markup)).toContain(`Ver ${UPCOMING_MAX - UPCOMING_PHONE} más`);
    expect(table(markup)).not.toContain("max-sm:hidden");
  });

  test("a day whose matches are all folded folds its name with them", async () => {
    const today = Array.from({ length: UPCOMING_PHONE }, (_, i) =>
      m(i + 1, NOW + (i + 1) * H, { suggested: true }),
    );
    const markup = await draw(
      upcoming([], board([...today, m(9, NOW + 22 * H, { suggested: true })]), NONE, NOW),
    );
    expect(list(markup)).toMatch(/<h3 class="[^"]*max-sm:hidden[^"]*">Mañana</);
    expect(list(markup)).toMatch(/<h3 class="(?![^"]*max-sm:hidden)[^"]*">Hoy</);
  });
});

describe("the hour of a row (UX-646)", () => {
  const drawn = (match: TodayMatch) => html(<TodayRow m={match} now={NOW} />);

  test("struck when the match was not played at it, never because its result is awaited", async () => {
    const off = await drawn(m(1, NOW + H, { status_group: "postponed", status: "PST" }));
    expect(off).toContain("line-through");
    expect(text(off)).toContain("Aplazado");
    const late = await drawn(m(2, NOW - 40 * MIN));
    expect(text(late)).toContain("Pendiente de resultado");
    expect(late).not.toContain("line-through");
  });
});
