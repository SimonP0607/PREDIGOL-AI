/// <reference types="bun" />
/**
 * Partidos, whole (UX-508): a full day opens on the big leagues and the reader's own with the rest closed, in an order that does not move
 * when a match starts; its row of chips has only what has something; a search and a filter open everything; and a day that is empty,
 * without the reader's own or that could not be read is said.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { ExchangeKey } from "@/lib/api/v1/types_exchanges";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import { AuthProvider } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import { dayBounds, setTimeZone } from "@/lib/time";
import { MatchesPage } from "./MatchesPage";
import { dayMatchesQuery } from "./query";
import { parseMatchesSearch } from "./viewState";

/** Saturday 26 December 2026, 11:35 in Bogotá. */
const NOW = Date.parse("2026-12-26T16:35:00Z");
const H = 3_600_000;

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setTimeZone("UTC");
});

const LEAGUES = {
  premier: { id: 1, name: "Premier League", provider_league_id: 39, country: "England" },
  colombia: { id: 2, name: "Primera A", provider_league_id: 239, country: "Colombia" },
  australia: { id: 3, name: "A-League", provider_league_id: 188, country: "Australia" },
  second: { id: 4, name: "Championship", provider_league_id: 40, country: "England" },
  belgium: { id: 5, name: "Jupiler Pro League", provider_league_id: 144, country: "Belgium" },
} as const;

let id = 0;
/** `n` matches of a league from `hours` after now (before it, they are over or in play). */
function matches(
  league: keyof typeof LEAGUES,
  n: number,
  hours: number,
  over: Partial<MatchSummary> = {},
): MatchSummary[] {
  return Array.from({ length: n }, (_, i) => {
    const at = NOW + hours * H + i * 60_000;
    const [finished, playing] = [hours < -2, hours <= 0 && hours >= -2];
    id += 1;
    return {
      id,
      provider_fixture_id: id,
      kickoff_at: new Date(at).toISOString(),
      status_short: finished ? "FT" : playing ? "2H" : "NS",
      status_group: finished ? "finished" : playing ? "live" : "scheduled",
      round: null,
      competition: { ...LEAGUES[league], season: 2026, competition_type: "domestic_league", is_tracked: true, priority_group: 4 }, // prettier-ignore
      home: { id: id * 10, name: `${LEAGUES[league].name} local ${i}`, provider_team_id: id * 10 },
      away: { id: id * 10 + 1, name: `Visita ${id}`, provider_team_id: id * 10 + 1 },
      score: finished
        ? ({ home: 2, away: 1, pen_home: null, pen_away: null } as MatchSummary["score"])
        : null,
      odds: { snapshots: 0, bookmakers: 9, markets: 0, first_captured_at: null, last_captured_at: null, near_close_snapshots: 0 }, // prettier-ignore
      predictions: 0,
      awaiting_result: false,
      forecast: { home: "0.24", draw: "0.26", away: "0.50", calibration: "CALIBRATED", known_at: "" }, // prettier-ignore
      ...over,
    } as MatchSummary;
  });
}
const follow = (m: MatchSummary): LiveMatch =>
  ({
    fixture_id: m.id,
    status: "2H",
    elapsed: 61,
    extra: null,
    goals_home: 0,
    goals_away: 1,
  }) as unknown as LiveMatch;

const TODAY = "2026-12-26";
const TOMORROW = "2026-12-27";

interface Day {
  day?: string;
  rows?: MatchSummary[];
  /** The day could not be read. */
  failed?: boolean;
  favorites?: Record<string, unknown> | null;
  role?: "USER" | "ADMIN";
  at?: string;
  /** Which bookmakers have each match, by its id, and which markets (UX-568); undefined: not read yet. */
  houses?: { fixture_id: number; bookmakers: number[]; exchanges: ExchangeKey[] }[];
}

async function page({
  day = TODAY,
  rows = [],
  failed = false,
  favorites = null,
  role = "USER",
  at,
  houses,
}: Day): Promise<string> {
  const client = new QueryClient({
    defaultOptions: { queries: { enabled: false, retry: false, staleTime: Infinity } },
  });
  client.setQueryData(["auth", "me"], { id: 1, role, my_books: true });
  client.setQueryData(live.favorites.queryKey, {
    leagues: [],
    teams: [],
    players: [],
    markets: [],
    suggested: favorites === null,
    personalization: true,
    max_leagues: 10,
    max_teams: 20,
    max_players: 20,
    max_markets: 5,
    ...favorites,
  });
  const key = dayMatchesQuery(day).queryKey;
  if (failed)
    client
      .getQueryCache()
      .build(client, { queryKey: key })
      .setState({
        status: "error",
        error: new LiveApiError("x", 503, "unavailable", null),
        fetchStatus: "idle",
      });
  else client.setQueryData(key, { rows, total: rows.length, status: "ok", generatedAt: "" });
  if (houses) {
    const { from, to } = dayBounds(day);
    client.setQueryData(live.dayHouses(from, to).queryKey, {
      data: { matches: houses, bookmakers: [], exchanges: [], generated_at: "" },
    });
  }
  client.setQueryData(live.liveBoard.queryKey, {
    data: { matches: rows.filter((m) => m.status_group === "live").map(follow) },
  });
  const nav = globalThis.navigator as { language?: string } | undefined;
  const stub = nav !== undefined && typeof nav.language !== "string";
  if (stub) Object.defineProperty(nav, "language", { value: "es-CO", configurable: true });
  const root = createRootRoute({
    component: () => (
      <QueryClientProvider client={client}>
        <AuthProvider>
          <Outlet />
        </AuthProvider>
      </QueryClientProvider>
    ),
  });
  const list = createRoute({
    getParentRoute: () => root,
    path: "/matches/",
    validateSearch: parseMatchesSearch,
    component: MatchesPage,
  });
  const router = createRouter({
    routeTree: root.addChildren([list]),
    history: createMemoryHistory({
      initialEntries: [at ?? (day === TODAY ? "/matches" : `/matches?day=${day}`)],
    }),
  });
  try {
    await router.load();
    return renderToStaticMarkup(<RouterProvider router={router} />);
  } finally {
    if (stub) delete (nav as { language?: string }).language;
  }
}

/** The competitions of the list, in order: open (with how many rows) or closed. */
function drawn(out: string): string[] {
  return out
    .split("<section ")
    .slice(1)
    .map((s) => {
      const name = /font-bold leading-tight[^>]*>([^<]*)</.exec(s)?.[1] ?? "?";
      const rows = s.match(/data-testid="match-row"/g)?.length ?? 0;
      return s.includes('data-open="true"') ? `${name}: ${rows}` : name;
    });
}
const chips = (out: string): string[] =>
  [
    ...(/data-testid="status-chips"[\s\S]*?<\/div>/.exec(out)?.[0] ?? "").matchAll(
      /<button[^>]*aria-pressed="(true|false)"[^>]*>([\s\S]*?)<\/button>/g,
    ),
  ].map((m) => {
    const words = (m[2] ?? "").replace(/<svg[\s\S]*?<\/svg>/g, "").replace(/<[^>]*>/g, " ");
    return `${words.replace(/\s+/g, " ").trim()}${m[1] === "true" ? " *" : ""}`;
  });

/** A full Saturday: 7 of the Premier League, 4 of Colombia's league, 5 of Belgium's, 12 of the second division, one of Australia. */
const saturday = () => [
  ...matches("australia", 1, -8),
  ...matches("premier", 4, -1.5),
  ...matches("premier", 3, 1),
  ...matches("second", 12, -1.5),
  ...matches("belgium", 5, 3),
  ...matches("colombia", 4, 5),
];

describe("a full day", () => {
  test("the big leagues open and whole, the rest closed, in the reader's order and not the alphabet's", async () => {
    const out = await page({ rows: saturday() });
    expect(drawn(out)).toEqual([
      "Primera A: 4",
      "Premier League: 7",
      "Jupiler Pro League",
      "Championship",
      "A-League",
    ]);
    // what is in play is said by the header of a closed one, and by its chip
    expect(out).toContain("12 en vivo");
    expect(chips(out)).toEqual(["Todos 29 *", "En vivo 16", "Próximos 12", "Terminados 1"]);
  });

  test("the same order before a ball is kicked", async () => {
    const early = saturday().map((m) => ({
      ...m,
      status_group: "scheduled" as const,
      status_short: "NS",
      kickoff_at: new Date(Date.parse(m.kickoff_at) + 24 * H).toISOString(),
    }));
    const out = await page({ day: TOMORROW, rows: early });
    expect(drawn(out).map((x) => x.split(":")[0])).toEqual([
      "Primera A",
      "Premier League",
      "Jupiler Pro League",
      "Championship",
      "A-League",
    ]);
    // nothing to tell apart tomorrow: no row of chips
    expect(out).not.toContain("status-chips");
  });

  test("what the percents are is said once, above the list; a day that is over has none", async () => {
    const note = "% de ganar, según PrediGol. Lo que falta hasta 100 es el empate.";
    const out = await page({ rows: saturday() });
    expect(out.split(note)).toHaveLength(2);
    expect(out).not.toContain("Con ≈");
    const doubtful = saturday().map((m) => ({
      ...m,
      forecast: { ...m.forecast!, calibration: "UNCALIBRATED" as const },
    }));
    expect(await page({ rows: doubtful })).toContain("Con ≈, el pronóstico es preliminar.");
    expect(await page({ rows: matches("premier", 8, -5) })).not.toContain("matches-chances-note");
  });

  test("a small day is all open", async () => {
    const out = await page({ rows: [...matches("australia", 2, 2), ...matches("belgium", 6, 3)] });
    expect(drawn(out)).toEqual(["Jupiler Pro League: 6", "A-League: 2"]);
  });

  test("a search, a state or a competition of the address: everything it finds, open and whole", async () => {
    const live = await page({ rows: saturday(), at: "/matches?status=live" });
    expect(drawn(live)).toEqual(["Premier League: 4", "Championship: 12"]);
    expect(chips(live)[1]).toBe("En vivo 16 *");
    expect(live).toContain("Ver cada partido en vivo");
    const found = await page({ rows: saturday(), at: "/matches?q=championship" });
    expect(drawn(found)).toEqual(["Championship: 12"]);
    expect(found).toContain('data-testid="applied-query"');
    const league = await page({ rows: saturday(), at: "/matches?competition=5" });
    expect(drawn(league)).toEqual(["Jupiler Pro League: 5"]);
  });
});

describe("the reader's own", () => {
  const mine = {
    leagues: [{ id: 4, name: "Championship", country: "England", logo_url: null, flag_url: null }],
  };

  test("with favourites that play, it opens on them; the chip says how many and everything is a tap away", async () => {
    const out = await page({ rows: saturday(), favorites: mine });
    expect(drawn(out)).toEqual(["Championship: 12"]);
    expect(chips(out).slice(0, 2)).toEqual(["Todos 29", "Mis favoritos 12 *"]);
    expect(out).toMatch(/aria-pressed="true" aria-label="Dejar de seguir Championship"/);
  });

  test("a team of theirs in a league that is cut: its match is there", async () => {
    const rows = [...saturday(), ...matches("second", 1, 6)];
    const last = rows.at(-1)!;
    const out = await page({
      rows,
      favorites: { teams: [{ id: last.home.id, name: last.home.name, logo_url: null }] },
      at: "/matches?day=2026-12-26",
    });
    // it opens on theirs; the whole day keeps it in sight too
    expect(drawn(out)).toEqual(["Championship: 1"]);
    expect(out).toContain(`Sigues a ${last.home.name}`);
  });

  test("when none of theirs plays, every match, and their chip with nothing in it", async () => {
    const out = await page({
      rows: [...matches("premier", 7, 2), ...matches("belgium", 5, 3)],
      favorites: mine,
    });
    expect(drawn(out)).toEqual(["Premier League: 7", "Jupiler Pro League: 5"]);
    expect(chips(out)).toEqual(["Todos 12 *", "Mis favoritos 0"]);
  });

  test("the suggested ones are nobody's: no chip and no lit star", async () => {
    const out = await page({ rows: saturday() });
    expect(out).not.toContain("Mis favoritos");
    expect(out).toContain('aria-label="Seguir Premier League"');
    expect(out).not.toMatch(/data-testid="league-star"[^>]*aria-pressed="true"/);
  });

  test("the owner's console account sees the common list, without stars", async () => {
    const out = await page({ rows: saturday(), role: "ADMIN", favorites: mine });
    expect(drawn(out)[0]).toBe("Primera A: 4");
    expect(out).not.toContain("league-star");
    expect(out).not.toContain("Mis favoritos");
  });
});

describe("a day with nothing to list", () => {
  test("no matches: it says so and offers today's", async () => {
    const out = await page({ day: TOMORROW });
    expect(out).toContain("No hay partidos este día");
    expect(out).toContain("Ver los partidos de hoy");
    expect(out).not.toContain("status-chips");
  });

  test("nothing with these filters is not a day without matches", async () => {
    const out = await page({ rows: saturday(), at: "/matches?q=nadie" });
    expect(out).toContain("Ningún partido coincide con estos filtros");
  });

  test("a day that could not be read says it, with another try", async () => {
    const out = await page({ failed: true });
    expect(out).not.toContain("No hay partidos este día");
    expect(out).toContain("Reintentar");
  });
});

describe("the reader's houses and markets (UX-568)", () => {
  const book = (id: number, provider_id: number, name: string) => ({ id, provider_id, name, recent: true }); // prettier-ignore
  const favorites = {
    bookmakers: [book(1, 32, "Betano"), book(2, 8, "Bet365")],
    exchanges: [{ key: "polymarket", name: "Polymarket", kind: "prediction" }],
  };
  const day = () => {
    const rows = [...matches("premier", 3, 3), ...matches("colombia", 2, -5)];
    const [a, b, c, over] = rows.map((m) => m.id) as [number, number, number, number];
    const houses = [
      { fixture_id: a, bookmakers: [4, 8, 32], exchanges: ["polymarket" as const] },
      { fixture_id: b, bookmakers: [8, 11], exchanges: [] },
      { fixture_id: c, bookmakers: [4, 11], exchanges: ["kalshi" as const] },
      { fixture_id: over, bookmakers: [8, 32], exchanges: [] },
    ];
    return { rows, houses };
  };
  /** What each row says of the reader's houses, for the eye. */
  const said = (out: string): string[] =>
    out
      .split('data-testid="match-row"')
      .slice(1)
      .map((r) =>
        [
          ...(r.split('data-testid="match-houses"')[1] ?? "").matchAll(
            /<span class="truncate">([^<]*)</g,
          ),
        ]
          .map((m) => m[1])
          .join(" "),
      );

  test("under each match to come, the ones that have it, in the reader's order; nothing under one that is over", async () => {
    const out = await page({ ...day(), favorites });
    // Colombia's two, over, come first
    expect(said(out)).toEqual(["", "", "Betano Bet365 Polymarket", "Bet365", ""]);
    expect(out).toContain("En Betano, Bet365 y Polymarket");
    expect(chips(out)).toContain("En mis casas 2");
  });

  test("who chose none, or a day that is over, sees the page as it was", async () => {
    const none = await page(day());
    expect(none).not.toContain("match-houses");
    expect(chips(none).join()).not.toContain("En mis casas");
    const past = await page({
      day: "2026-12-25",
      rows: matches("premier", 2, -30),
      favorites,
    });
    expect(chips(past).join()).not.toContain("En mis casas");
    expect(drawn(past)).toHaveLength(1);
  });

  test("the list keeps its place until they are read: a row never grows under the finger", async () => {
    const out = await page({ rows: day().rows, favorites });
    expect(drawn(out)).toEqual([]);
    expect(chips(out)).toContain("En mis casas");
  });
});
