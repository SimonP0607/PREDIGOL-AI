/// <reference types="bun" />
/**
 * Inicio, whole (UX-506): the order of its blocks on a phone, that a match is said once however many answers bring it, that the note on
 * forecasts is there once, what a reader without favourites and one in «Solo fútbol» get, and that a day that could not be read is
 * said and never told as a day without matches or without picks.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import { setPricesOff } from "@/lib/display";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { HomePage } from "./HomePage";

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
  setPricesOff(false);
});

const badge = (id: number, name: string) => ({ id, name, logo_url: null });
const competition = {
  id: 1,
  name: "Liga BetPlay",
  country: "Colombia",
  logo_url: null,
  flag_url: null,
};
const teams = (id: number) => ({
  home: badge(id * 10, `Local ${id}`),
  away: badge(id * 10 + 1, `Visita ${id}`),
});
const at = (hours: number) => new Date(NOW + hours * H).toISOString();

const match = (id: number, hours: number, over: Record<string, unknown> = {}) => ({
  fixture_id: id,
  kickoff_at: at(hours),
  status_group: "scheduled",
  status: "NS",
  elapsed: null,
  extra: null,
  goals_home: null,
  goals_away: null,
  competition,
  ...teams(id),
  suggested: false,
  followed: null,
  forecast: { outcome: "home", probability: "0.52", calibrated: true },
  headline: null,
  has_reading: false,
  context: [],
  ...over,
});
const playing = (id: number) => ({
  fixture_id: id,
  kickoff_at: at(-1),
  competition: "Liga BetPlay",
  country: "Colombia",
  ...teams(id),
  status: "2H",
  elapsed: 61,
  extra: null,
  goals_home: 0,
  goals_away: 1,
  events: [],
  statistics: [],
  main_odds: [],
  data_status: "ok",
});
const result = (id: number, hours: number) => ({
  fixture_id: id,
  kickoff_at: at(hours),
  competition,
  ...teams(id),
  status: "FT",
  goals_home: 2,
  goals_away: 1,
});
const pick = (rank: number, fixture: number) => ({
  rank,
  pick_id: 100 + rank,
  match: {
    fixture_id: fixture,
    kickoff_at: at(6),
    status_group: "scheduled",
    status_short: "NS",
    competition,
    ...teams(fixture),
    score_home: null,
    score_away: null,
  },
  market_key: "1X2",
  selection: "Home",
  line: "0",
  stage: "final",
  selected_at: at(-3),
  odds: "1.9200",
  bookmaker: null,
  price_at: at(-3),
  p_model: "0.5800",
  p_low: "0.5200",
  p_market: "0.5100",
  ev: "0.1140",
  model: null,
  status: "PENDING",
  profit_units: null,
  settled_at: null,
  user_status: "RECOMMENDED",
  status_reason: "approved",
  context_pending: false,
});

const ok = (data: unknown) => ({ status: "ok", data, reason: null, meta: {} });
const team = { kind: "team", names: ["Local 1"] };

/** The reader's own: one in play (1), one to come (2) and one that ended (3); the board brings all three again. */
const BOARD = {
  day: "2026-12-26",
  suggested: [],
  suggested_team: "Colombia",
  matches: ok([
    match(1, -1, {
      status_group: "live",
      status: "2H",
      elapsed: 61,
      goals_home: 0,
      goals_away: 1,
      followed: team,
      suggested: true,
    }),
    match(2, 4, { followed: team, suggested: true }),
    match(3, -5, {
      status_group: "finished",
      status: "FT",
      goals_home: 2,
      goals_away: 1,
      followed: team,
      suggested: true,
    }),
    match(4, 5, { suggested: true }),
    match(5, 22, { suggested: true }),
  ]),
  no_pick: ok({ day: "2026-12-26", state: "none", stage: "odds", reason: "no_price", matches: 9 }),
  following: {
    suggested: false,
    personalization: true,
    leagues: [],
    teams: [badge(10, "Local 1")],
    next: [],
  },
};
const HOME = {
  source: "qualified",
  data_freshness: { live_at: at(0) },
  relevant: ok([
    {
      match: playing(1),
      reasons: [
        { code: "stakes", params: { team: "Local 1", pressure: "title", state: "behind" } },
      ],
    },
  ]),
  at_stake: ok([
    { ...result(2, 4), reason: { code: "final", params: {} } },
    { ...result(4, 5), reason: { code: "final", params: {} } },
  ]),
  live: ok([playing(6)]),
  results: ok([result(3, -5), result(7, -8)]),
};
const ME = {
  personalization: true,
  chosen: true,
  players: [
    {
      id: 7,
      name: "Jugador Uno",
      position: "Midfielder",
      team: badge(10, "Local 1"),
      state: "starter",
      reason: null,
      next: null,
    },
  ],
  markets: [],
  picks: null,
  notices: {
    available: true,
    devices: 1,
    lineup: true,
    bells: [{ fixture_id: 2, kickoff_at: at(4), minutes_before: 30, competition, ...teams(2) }],
  },
};
const DAY = {
  day: "2026-12-26",
  timezone: "America/Bogota",
  evaluation_mode: false,
  reason: null,
  set: { items: [pick(1, 4)] },
  daily_parlay: null,
  multiday_parlay: null,
};
const NEWS = {
  suggested: false,
  items: [
    {
      match: {
        fixture_id: 2,
        kickoff_at: at(4),
        status_group: "scheduled",
        home: "Local 2",
        away: "Visita 2",
        competition: "Liga BetPlay",
        followed: team,
      },
      item: {
        id: "n1",
        kind: "injury",
        status: "CONFIRMED",
        relevance: "high",
        team: { id: 20, name: "Local 2", side: "home" },
        player: null,
        published_at: at(-2),
        published_day_only: false,
        seen_at: at(-2),
        claims: [],
        other_sources: 0,
      },
    },
  ],
};
const NOTHING = { suggested: true, personalization: true, leagues: [], teams: [], next: [] };

interface Day {
  today?: unknown;
  home?: unknown;
  me?: unknown;
  daily?: unknown;
  news?: unknown;
}

const PATHS = {
  today: live.today.queryKey,
  home: live.home(undefined).queryKey,
  me: live.meToday.queryKey,
  daily: live.daily(undefined).queryKey,
  news: live.todayNews.queryKey,
};

/** Inicio with a day already read; `failed` are the answers that did not come. */
function draw(
  over: Day = {},
  { failed = [], more }: { failed?: (keyof Day)[]; more?: (client: QueryClient) => void } = {},
): Promise<string> {
  const day = { today: BOARD, home: HOME, me: ME, daily: DAY, news: NEWS, ...over };
  return renderPage(<HomePage />, (client) => {
    for (const key of Object.keys(PATHS) as (keyof Day)[]) {
      if (failed.includes(key)) {
        client
          .getQueryCache()
          .build(client, { queryKey: PATHS[key] })
          .setState({
            status: "error",
            fetchStatus: "idle",
            error: new LiveApiError("down", 503, "unavailable", `req-${key}`),
          });
      } else client.setQueryData(PATHS[key], key === "me" ? day.me : ok(day[key]));
    }
    more?.(client);
  });
}

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

/** The blocks that are on the page, in the order a phone gives them. */
function onPhone(html: string): string[] {
  const NAMES = [
    "home-hero",
    "daily-set",
    "home-today",
    "choose-prompt",
    "home-players",
    "home-parlay-daily",
    "home-live",
    "home-upcoming",
    "home-news",
    "home-notices",
    "home-results",
  ];
  const slots = [...html.matchAll(/<div class="order-(\d) /g)].map((x) => ({
    order: Number(x[1]),
    at: x.index,
  }));
  return NAMES.flatMap((name) => {
    const i = html.indexOf(`data-testid="${name}"`);
    if (i < 0) return [];
    const slot = slots.filter((s) => s.at < i).at(-1);
    return [{ name, order: slot?.order ?? 0, at: i }];
  })
    .sort((a, b) => a.order - b.order || a.at - b.at)
    .map((x) => x.name);
}

/** A block's own markup: up to the end of its section, whatever sections it has inside (a card is one). */
function blockOf(html: string, name: string): string {
  const id = html.indexOf(`data-testid="${name}"`);
  if (id < 0) return "";
  const start = html.lastIndexOf("<section", id);
  let depth = 0;
  for (const tag of html.slice(start).matchAll(/<section|<\/section>/g)) {
    depth += tag[0] === "<section" ? 1 : -1;
    if (depth === 0) return html.slice(start, start + tag.index);
  }
  return "";
}

/** Which matches a block shows. */
const fixtures = (html: string, name: string): number[] =>
  [...blockOf(html, name).matchAll(/data-fixture="(\d+)"/g)].map((x) => Number(x[1]));

describe("Inicio of a reader who follows teams", () => {
  test("the day first, then what is theirs, then what is live and what comes; the results at the end", async () => {
    expect(onPhone(await draw())).toEqual([
      "home-hero",
      "daily-set",
      "home-today",
      "home-players",
      "home-live",
      "home-upcoming",
      "home-news",
      "home-notices",
      "home-results",
    ]);
  });

  test("a match is said once: what «Tus partidos» shows is not in live, in the next ones nor in the results", async () => {
    const html = await draw();
    expect(fixtures(html, "home-today")).toEqual([1, 2, 3]);
    expect(fixtures(html, "home-live")).toEqual([6]);
    // the next ones are written twice, a list for a phone and a table for a wide column: only one of them shows
    expect(fixtures(html, "home-upcoming")).toEqual([4, 5, 4, 5]);
    expect(fixtures(html, "home-results")).toEqual([7]);
    // and why it is worth a look is not lost with it: its row in «Tus partidos» says it
    expect(words(html)).toContain("Local 1 pelea el título y ahora pierde.");
  });

  test("what a forecast is, once on the page", async () => {
    expect((await draw()).match(/data-testid="forecast-note"/g)).toHaveLength(1);
  });

  test("the way to change the favourites is there once, beside their matches", async () => {
    const html = await draw();
    expect(html.match(/data-testid="layer-edit"/g)).toHaveLength(1);
    expect(html).not.toContain('data-testid="choose-prompt"');
  });
});

describe("a day without picks opens with a match (UX-618)", () => {
  const forecast = {
    outcome: "home",
    probability: "0.52",
    calibrated: true,
    home: "0.52",
    draw: "0.27",
    away: "0.21",
  };
  const today = {
    ...BOARD,
    matches: ok(
      (BOARD.matches.data as ReturnType<typeof match>[]).map((m) => ({ ...m, forecast })),
    ),
  };
  const daily = { ...DAY, set: null };

  test("the reader's own first, and no other block says it again", async () => {
    const html = await draw({ today, daily });
    const hero = blockOf(html, "home-hero");
    expect(hero).toContain('data-fixture-id="2"');
    expect(words(hero)).toContain("Local 2");
    expect(words(hero)).toContain("52 %");
    expect(fixtures(html, "home-today")).toEqual([1, 3]);
    expect(new Set(fixtures(html, "home-upcoming"))).toEqual(new Set([4, 5]));
    expect(words(html).match(/no hay picks/gi)).toHaveLength(1);
    expect(html.match(/data-testid="forecast-note"/g)).toHaveLength(1);
  });

  test("who follows nobody gets what is played for something, and it leaves the next ones", async () => {
    const me = { ...ME, chosen: false, players: [], notices: null };
    const html = await draw({ today: { ...today, following: NOTHING }, me, daily });
    expect(blockOf(html, "home-hero")).toContain('data-fixture-id="2"');
    expect(new Set(fixtures(html, "home-upcoming"))).toEqual(new Set([4, 5]));
  });

  test("on a day with picks they are what it opens with, and the match is where it always was", async () => {
    const html = await draw({ today });
    expect(blockOf(html, "home-hero")).toContain('data-state="picks"');
    expect(fixtures(html, "home-today")).toEqual([1, 2, 3]);
  });

  test("in «solo fútbol» it opens with the match too, without a word of picks", async () => {
    const html = await draw(
      { today },
      {
        more: (client) =>
          client.setQueryData(["auth", "me"], {
            id: 1,
            role: "USER",
            wellbeing: { available: true, active: true },
          }),
      },
    );
    expect(blockOf(html, "home-hero")).toContain('data-fixture-id="2"');
    expect(words(html)).not.toMatch(/\bpicks?\b|parlay/i);
  });

  test("a next match of a league they follow does not say the league twice; a team's says whose it is", async () => {
    const next = (id: number, hours: number, followed: unknown) => ({
      ...match(id, hours),
      followed,
    });
    const own = {
      ...BOARD,
      matches: ok([]),
      following: {
        ...BOARD.following,
        next: [
          next(8, 30, { kind: "league", names: ["Liga BetPlay"] }),
          next(9, 54, { kind: "team", names: ["Local 9"] }),
        ],
      },
    };
    const html = await draw({ today: own });
    expect(fixtures(html, "home-today")).toEqual([8, 9]);
    expect(html.match(/data-testid="today-next-of"/g)).toHaveLength(1);
    expect(words(html)).toContain("Próximo de Local 9");
  });
});

describe("Inicio of a reader with no favourites", () => {
  const today = { ...BOARD, following: NOTHING };
  const me = { ...ME, chosen: false, players: [], notices: null };

  test("nothing says «tuyo»; one line asks for their teams and the rest is all there", async () => {
    const html = await draw({ today, me });
    expect(onPhone(html)).toEqual([
      "home-hero",
      "daily-set",
      "choose-prompt",
      "home-live",
      "home-upcoming",
      "home-news",
      "home-results",
    ]);
    expect(html).not.toContain('data-testid="layer-edit"');
    expect(fixtures(html, "home-live")).toEqual([1, 6]);
    expect(new Set(fixtures(html, "home-upcoming"))).toEqual(new Set([2, 4, 5]));
    expect(fixtures(html, "home-results")).toEqual([3, 7]);
  });

  test("whoever has just opened their account is asked for their team once: the first steps do it, while their free days last (UX-640)", async () => {
    const asked = async (state: string) =>
      (
        await draw(
          { today, me },
          {
            more: (c) =>
              c.setQueryData(["auth", "me"], (was: object | undefined) => ({
                ...was,
                membership: { state, kind: "trial", ends_at: null, days_left: 1, limited: false },
              })),
          },
        )
      ).includes('data-testid="choose-prompt"');
    expect([await asked("trial"), await asked("expiring"), await asked("grace")]).toEqual([
      false,
      false,
      true,
    ]);
  });

  test("a day without picks is said once: the hero has it, and no empty card repeats it", async () => {
    const html = await draw({ today, me, daily: { ...DAY, set: null } });
    const page = words(html);
    expect(page.match(/no hay picks/gi)).toHaveLength(1);
    expect(page).toContain("De los 9 partidos de hoy, ninguno cumple");
    expect(html).not.toContain('data-testid="daily-set"');
    expect(page).not.toContain("no hay parlays");
  });
});

describe("«Solo fútbol» or a pause", () => {
  test("no picks, no parlay and no note that speaks of picks; the matches, the news and the results stay", async () => {
    const html = await draw(
      {},
      {
        more: (client) =>
          client.setQueryData(["auth", "me"], {
            id: 1,
            role: "USER",
            wellbeing: { available: true, active: true },
          }),
      },
    );
    expect(onPhone(html)).toEqual([
      "home-today",
      "home-players",
      "home-live",
      "home-upcoming",
      "home-news",
      "home-notices",
      "home-results",
    ]);
    expect(words(html)).not.toMatch(/\bpicks?\b|parlay/i);
  });
});

describe("a day that could not be read", () => {
  const alerts = (html: string) => html.match(/role="alert"/g)?.length ?? 0;

  test("/today fails, for a reader with favourites: said where their matches would be, once", async () => {
    const html = await draw({ daily: { ...DAY, set: null } }, { failed: ["today"] });
    expect(alerts(html)).toBe(1);
    expect(words(blockOf(html, "home-today"))).toContain("req-today");
    // the picks were read and there are none; why is not known, and it is not guessed
    expect(words(blockOf(html, "home-hero"))).toContain(
      "Hoy no hay picks No pudimos cargar el motivo.",
    );
  });

  test("/today fails, for a reader without them: said where the next matches would be", async () => {
    const me = { ...ME, chosen: false, players: [], notices: null };
    const home = { ...HOME, at_stake: ok([]) };
    const html = await draw({ me, home }, { failed: ["today"] });
    expect(alerts(html)).toBe(1);
    expect(words(blockOf(html, "home-upcoming"))).toContain("req-today");
  });

  test("/home fails: live and results say so, the reader's matches and the next ones stay", async () => {
    const html = await draw({}, { failed: ["home"] });
    expect(words(html)).toContain("req-home");
    expect(fixtures(html, "home-today")).toEqual([1, 2, 3]);
    expect(new Set(fixtures(html, "home-upcoming"))).toEqual(new Set([4, 5]));
    expect(html).not.toContain('data-testid="results-empty"');
  });

  test("/daily fails: the picks say so with a retry; nobody reads «no hay picks»", async () => {
    const html = await draw({}, { failed: ["daily"] });
    expect(html).not.toContain('data-testid="home-hero"');
    expect(words(html)).toContain("req-daily");
    expect(words(html)).not.toMatch(/no hay picks/i);
  });
});
