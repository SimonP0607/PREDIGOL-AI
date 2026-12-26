/// <reference types="bun" />
/**
 * «Tus partidos» (plan UX, A9 and A13; UX-506), rendered from GET /today: today's with why each is the reader's, the forecast labelled
 * («estimación preliminar») and one line; one that starts within the hour says in how many minutes; one that ended, its score and the way
 * to its Postpartido; once none is left to play, the next match of each favourite; and a failure with its retry, never an empty list.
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
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { LiveApiError } from "@/lib/api/v1/client";
import type { NextFixture, Today, TodayMatch } from "@/lib/api/v1/types_today";
import { myMatches } from "./today";
import { TodayBlock, type TodayQuery } from "./TodayBlocks";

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
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const TZ = "America/Bogota";
/** Saturday 24 October 2026, 10:00 in Bogotá. */
const NOW = Date.parse("2026-10-24T15:00:00Z");
const H = 3_600_000;
let next = 500;

function m(over: Partial<TodayMatch> & { at: number }): TodayMatch {
  const { at, ...rest } = over;
  const id = next++;
  return {
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    status_group: "scheduled",
    status: "NS",
    elapsed: null,
    goals_home: null,
    goals_away: null,
    competition: {
      id: 1,
      name: "Liga BetPlay",
      country: "Colombia",
      logo_url: null,
      flag_url: null,
    },
    home: { id: 1, name: "Nacional", logo_url: null },
    away: { id: 2, name: "Millonarios", logo_url: null },
    suggested: true,
    followed: { kind: "league", names: ["Liga BetPlay"] },
    forecast: null,
    headline: null,
    has_reading: false,
    context: [],
    ...rest,
  };
}

/** The board of a reader who follows leagues or teams of their own. */
function board(matches: TodayMatch[], ahead: NextFixture[] = []): Today {
  return {
    day: "2026-10-24",
    suggested: [],
    suggested_team: null,
    matches: { status: matches.length ? "ok" : "empty", data: matches, reason: null },
    no_pick: { status: "ok", data: null, reason: null },
    following: {
      suggested: false,
      personalization: true,
      leagues: [],
      teams: [{ id: 7, name: "Santa Fe", logo_url: null }],
      next: ahead,
    },
  } as unknown as Today;
}

function ahead(id: number, at: number, name = "Santa Fe"): NextFixture {
  return {
    followed: { kind: "team", names: [name] },
    fixture_id: id,
    kickoff_at: new Date(at).toISOString(),
    competition: { id: 9, name: "Copa", country: "Colombia", logo_url: null, flag_url: null },
    home: { id: 7, name, logo_url: null },
    away: { id: 8, name: "Junior", logo_url: null },
  };
}

function loaded(today: Today, over: Record<string, unknown> = {}): TodayQuery {
  return {
    isPending: false,
    isError: false,
    data: { status: "ok", data: today, reason: null, meta: {} },
    error: null,
    dataUpdatedAt: NOW,
    refetch: () => Promise.resolve(),
    ...over,
  } as unknown as TodayQuery;
}

function failed(): TodayQuery {
  return {
    isPending: false,
    isError: true,
    data: undefined,
    error: new LiveApiError("down", 503, "unavailable", "req-123"),
    dataUpdatedAt: 0,
    refetch: () => Promise.resolve(),
  } as unknown as TodayQuery;
}

const block = (today: Today, props: Partial<Parameters<typeof TodayBlock>[0]> = {}) =>
  html(<TodayBlock query={loaded(today)} mine={myMatches(today, TZ, NOW)} now={NOW} {...props} />);

describe("«Tus partidos de hoy»", () => {
  test("a match with why it is theirs, the forecast labelled and a line of its reading", async () => {
    const match = m({
      at: NOW + 2 * H,
      forecast: { outcome: "away", probability: "0.523", calibrated: false },
      headline: { code: "match_kind", params: { kind: "final" }, ref: "packet:fixture" },
      has_reading: true,
    });
    const markup = await block(board([match]));
    const page = text(markup);
    expect(markup).toContain(`href="/matches/${match.fixture_id}"`);
    expect(page).toStartWith("Tus partidos de hoy");
    expect(page).toContain("Tu liga");
    expect(markup).toContain('data-testid="today-why"');
    expect(page).toContain("Pronóstico: gana Millonarios 52 %");
    expect(page).toContain("estimación preliminar");
    expect(markup).toContain('data-testid="today-headline"');
    expect(page).not.toMatch(/\bvalor\b/i);
    expect(page).not.toContain("en 120 min");
  });

  test("why each one is theirs: the team they follow, or their league", async () => {
    const byTeam = m({ at: NOW + 2 * H, followed: { kind: "team", names: ["Santa Fe"] } });
    const byLeague = m({ at: NOW + 3 * H });
    const notMine = m({ at: NOW + 4 * H, followed: null });
    const markup = await block(board([byTeam, byLeague, notMine]));
    expect(text(markup)).toContain("Sigues a Santa Fe");
    expect(markup).toContain("porque sigues a Santa Fe");
    expect(text(markup)).toContain("Tu liga");
    expect(markup).not.toContain(`data-fixture="${notMine.fixture_id}"`);
  });

  test("one that starts within the hour says in how many minutes; the others, only their hour", async () => {
    const soon = m({ at: NOW + 25 * 60_000 });
    const later = m({ at: NOW + 5 * H });
    const page = text(await block(board([soon, later])));
    expect(page).toContain("10:25 en 25 min");
    expect(page.match(/en \d+ min/g)).toHaveLength(1);
  });

  test("one that ended: its score and the way to its Postpartido, with no forecast left", async () => {
    const done = m({
      at: NOW - 4 * H,
      status_group: "finished",
      status: "FT",
      goals_home: 2,
      goals_away: 1,
      forecast: { outcome: "home", probability: "0.6", calibrated: true },
      headline: { code: "match_kind", params: { kind: "final" }, ref: "packet:fixture" },
    });
    const markup = await block(board([done, m({ at: NOW + H })]));
    expect(markup).toContain(`href="/matches/${done.fixture_id}#postmatch"`);
    expect(text(markup)).toContain("Final");
    expect(markup).not.toContain('data-testid="today-forecast"');
    expect(markup).not.toContain('data-testid="today-headline"');
  });

  test("a match in play says what «En vivo ahora» would have said of it: it is left out there", async () => {
    const playing = m({
      at: NOW - H,
      status_group: "live",
      status: "2H",
      elapsed: 61,
      goals_home: 0,
      goals_away: 1,
    });
    const line = "Nacional pelea el título y ahora pierde.";
    const lines = new Map([[playing.fixture_id, line]]);
    expect(text(await block(board([playing]), { lines }))).toContain(line);
  });

  test("the way to change the favourites is beside the title, and the suggestion under it", async () => {
    const markup = await block(board([m({ at: NOW + H })]), {
      action: <button type="button">Editar favoritos</button>,
      suggestion: <p>¿Agregas la Serie A a tus ligas?</p>,
    });
    const page = text(markup);
    expect(page).toStartWith(
      "Tus partidos de hoy Editar favoritos ¿Agregas la Serie A a tus ligas?",
    );
  });

  test("a phone keeps five; a day with more than the list holds says how many are in Partidos", async () => {
    const many = Array.from({ length: 11 }, (_, i) => m({ at: NOW + (i + 1) * 600_000 }));
    const markup = await block(board(many));
    expect(markup.match(/data-testid="today-row"/g)).toHaveLength(8);
    expect(text(markup)).toContain("Ver 3 más");
    const all = markup.match(/<a [^>]*data-testid="today-all"[^>]*>/)?.[0];
    expect(all).toContain('href="/matches"');
    // on a phone it waits for the list to be open: two «3 more» at once would read as the same ones
    expect(all).toContain("max-sm:hidden");
    expect(text(markup)).toContain("Ver los otros 3 de hoy");
  });
});

describe("«Tus próximos partidos»", () => {
  test("none of theirs plays today: the next match of each favourite, and whose it is", async () => {
    const markup = await block(
      board([m({ at: NOW + H, followed: null })], [ahead(901, NOW + 30 * H)]),
    );
    const page = text(markup);
    expect(page).toStartWith("Tus próximos partidos");
    expect(page).toContain("Mañana · 16:00");
    expect(page).toContain("Próximo de Santa Fe");
    expect(markup).toContain('href="/matches/901"');
    expect(page).not.toContain("Hoy no");
  });

  test("all of theirs ended: the scores first and, under them, what comes next", async () => {
    const done = m({
      at: NOW - 4 * H,
      status_group: "finished",
      status: "FT",
      goals_home: 2,
      goals_away: 1,
    });
    const page = text(await block(board([done], [ahead(901, NOW + 30 * H)])));
    expect(page).toStartWith("Tus partidos de hoy");
    expect(page.indexOf("Lo que viene")).toBeGreaterThan(page.indexOf("Final"));
    expect(page).toContain("Próximo de Santa Fe");
  });

  test("nothing today and nothing ahead: one line that says it", async () => {
    const markup = await block(board([]));
    expect(markup).toContain('data-testid="today-empty"');
    expect(text(markup)).toBe(
      "Tus próximos partidos Tus ligas y equipos no tienen partidos próximos.",
    );
  });
});

describe("when the board cannot be read", () => {
  test("a failure: its reference and a retry, never «no matches»", async () => {
    const page = text(await html(<TodayBlock query={failed()} mine={null} now={NOW} />));
    expect(page).toContain("req-123");
    expect(page).toContain("Reintentar");
    expect(page).not.toContain("no tienen partidos");
  });

  test("a refresh that fails keeps the matches, with a small notice and no error card (plan Inicio, 1.4)", async () => {
    const today = board([m({ at: NOW + 2 * H })]);
    const query = loaded(today, {
      isError: true,
      error: new LiveApiError("down", 503, "unavailable", "req-456"),
    });
    const markup = await block(today, { query });
    const page = text(markup);
    expect(markup).toContain('data-testid="stale-note"');
    expect(page).toContain("No se pudo actualizar");
    expect(page).toContain("Reintentar");
    expect(page).not.toContain("req-456");
    expect(markup).not.toContain('role="alert"');
    expect(markup).toContain('data-testid="today-list"');
  });

  test("an answer that is fine carries no notice", async () => {
    expect(await block(board([m({ at: NOW + H })]))).not.toContain('data-testid="stale-note"');
  });
});

describe("one clock for every row (plan Inicio, 2.2)", () => {
  const live = (over: Partial<TodayMatch>) =>
    m({ at: NOW - 50 * 60_000, status_group: "live", goals_home: 1, goals_away: 0, ...over });

  test("the minute carries its stoppage time", async () => {
    const row = live({ status: "2H", elapsed: 90, extra: 4 });
    expect(text(await block(board([row])))).toContain("90+4'");
  });

  test("a break says its word, the same as the live list", async () => {
    const page = text(await block(board([live({ status: "HT", elapsed: 45 })])));
    expect(page).toContain("Descanso");
    expect(page).not.toContain("Desc.");
    const pens = live({ status: "P", elapsed: 120 });
    expect(text(await block(board([pens])))).toContain("Penaltis");
  });
});
