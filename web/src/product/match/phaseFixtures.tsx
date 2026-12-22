/**
 * Controlled fixtures for the Match Center's three moments (UX-275): a match before kick-off, in play and finished, drawn as a
 * reader would get it. They are NAMED fixtures - Cordillera v Altiplano, a made-up match - and stand for states that were not
 * observed in production on the day: no test here says that a real match looked like this.
 */
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/lib/auth/AuthProvider";
import type {
  H2HMatch,
  LiveQuote,
  MatchEvent,
  StandingLine,
  TeamStatLine,
} from "@/lib/api/v1/types_center";
import type { MatchCtx } from "./context";

export type Phase = MatchCtx["phase"];

export const KICKOFF = "2026-10-12T18:00:00Z";

export function standing(
  side: "home" | "away",
  team: string,
  rank: number,
  before: boolean,
): StandingLine {
  return {
    side,
    team,
    rank,
    points: 20 - rank,
    played: 9,
    wins: 5,
    draws: 2,
    losses: 2,
    goals_for: 14,
    goals_against: 9,
    form: "WWDLW",
    group: null,
    snapshot_at: "2026-10-12T20:10:00Z",
    before_kickoff: before,
  };
}

function stat(side: "home" | "away", over: Partial<TeamStatLine>): TeamStatLine {
  return {
    side,
    shots: null,
    shots_on_target: null,
    shots_off_target: null,
    shots_blocked: null,
    shots_inside_box: null,
    shots_outside_box: null,
    corners: null,
    fouls: null,
    offsides: null,
    yellow_cards: null,
    red_cards: null,
    saves: null,
    possession_pct: null,
    passes: null,
    passes_accurate: null,
    expected_goals: null,
    fetched_at: "2026-10-12T20:00:00Z",
    source: "api-football",
    ...over,
  };
}

function event(
  seq: number,
  minute: number,
  side: "home" | "away",
  type: string,
  detail: string,
): MatchEvent {
  return {
    seq,
    minute,
    extra_minute: null,
    side,
    player: "Jugador",
    player_id: seq,
    assist: null,
    type,
    detail,
    comments: null,
  };
}

export function meeting(id: number, kickoff: string): H2HMatch {
  return {
    fixture_id: id,
    kickoff_at: kickoff,
    competition: "Liga",
    home: "Cordillera",
    away: "Altiplano",
    goals_home: 1,
    goals_away: 0,
    regulation_goals_home: 1,
    regulation_goals_away: 0,
    after_extra_time: false,
    penalties_home: null,
    penalties_away: null,
    scope: "same_competition",
    home_side_was: "home",
    weight: 1,
  };
}

function quote(selection: string, odds: number, suspended: boolean): LiveQuote {
  return {
    market_key: "1X2",
    provider_bet_id: 1,
    selection,
    line: "0",
    odds: String(odds),
    suspended,
    main_line: null,
    captured_at: "2026-10-12T19:20:00Z",
    minute: 62,
  } as unknown as LiveQuote;
}

const ok = <T,>(data: T) => ({ status: "ok", data, reason: null });
const empty = { status: "empty", data: [], reason: null };

/** The last pre-match capture of a 1X2 market: three selections at one bookmaker, seen at 17:00 on the match day. */
export function prematchQuotes(withOthers = false) {
  const others = withOthers
    ? [
        { market_key: "OU", selection: "Over", line: "2.5", odds: "1.80" },
        { market_key: "OU", selection: "Under", line: "2.5", odds: "2.00" },
        { market_key: "BTTS", selection: "Yes", line: "0", odds: "1.70" },
        { market_key: "BTTS", selection: "No", line: "0", odds: "2.10" },
      ].map((o, i) => ({
        bookmaker_id: 1,
        bookmaker: "Casa Dos",
        market_key: o.market_key,
        selection: o.selection,
        line: o.line,
        odds_decimal: o.odds,
        implied_probability: "0.5",
        captured_at: "2026-10-12T17:00:00Z",
        minutes_to_ko: 60,
        source: "prematch",
        payload_hash: `o${i}`,
      }))
    : [];
  return [
    ...others,
    ...["Home", "Draw", "Away"].map((selection, i) => ({
      bookmaker_id: 1,
      bookmaker: "Casa Dos",
      market_key: "1X2",
      selection,
      line: "0",
      odds_decimal: String([1.9, 3.3, 4.1][i]),
      implied_probability: "0.5",
      captured_at: "2026-10-12T17:00:00Z",
      minutes_to_ko: 60,
      source: "prematch",
      payload_hash: `h${i}`,
    })),
  ];
}

export interface FixtureOptions {
  /** Whether the standings already count this match (the provider's own flag). */
  tableCounts?: boolean;
  /** Pre-match quotes the capture kept. */
  withQuotes?: boolean;
  /** Besides the 1X2, over/under 2.5 and both teams to score. */
  withOtherMarkets?: boolean;
  /** Suspend the in-play prices. */
  suspended?: boolean;
}

export function phaseCtx(phase: Phase, opts: FixtureOptions = {}): MatchCtx {
  const started = phase !== "scheduled";
  const counts = opts.tableCounts ?? false;
  return {
    fixtureId: "9001",
    phase,
    showAdmin: false,
    score: started ? { home: 2, away: 1 } : null,
    match: {
      id: 9001,
      kickoff_at: KICKOFF,
      home: { id: 1, name: "Cordillera", logo_url: null },
      away: { id: 2, name: "Altiplano", logo_url: null },
      competition: { id: 177, name: "Liga" },
      score: { et_home: null, et_away: null, pen_home: null, pen_away: null },
    },
    goTo: () => {},
    markets: opts.withQuotes ? ok(prematchQuotes(opts.withOtherMarkets)) : empty,
    priceStatus: [],
    center: {
      data: {
        events: started
          ? ok([
              event(1, 23, "home", "Goal", "Normal Goal"),
              event(2, 40, "away", "Card", "Yellow Card"),
              event(3, 58, "away", "Goal", "Normal Goal"),
              event(4, 81, "home", "Goal", "Normal Goal"),
            ])
          : empty,
        statistics: started
          ? ok([
              stat("home", { shots: 16, shots_on_target: 6, corners: 7, possession_pct: "58" }),
              stat("away", { shots: 9, shots_on_target: 3, corners: 3, possession_pct: "42" }),
            ])
          : empty,
        lineups: empty,
        players: empty,
        absences: empty,
        form: empty,
        standings: ok([
          standing("home", "Cordillera", 3, !counts),
          standing("away", "Altiplano", 7, !counts),
        ]),
        h2h: ok([
          meeting(11, "2026-03-01T18:00:00Z"),
          meeting(9001, KICKOFF),
          meeting(12, "2026-10-13T18:00:00Z"),
        ]),
        live_states: empty,
        live_odds:
          phase === "live"
            ? ok([
                quote("Home", 1.85, opts.suspended ?? false),
                quote("Draw", 3.4, opts.suspended ?? false),
                quote("Away", 4.2, opts.suspended ?? false),
              ])
            : empty,
        live_movement: empty,
        standings_tables: [],
      },
      loading: false,
      error: null,
      status: null,
      retry: () => {},
    },
  } as unknown as MatchCtx;
}

/** Renders a node as a reader would get it: the query client idle (nothing fetched) and the auth provider on. */
export async function renderPage(
  node: ReactNode,
  seed?: (client: QueryClient) => void,
  /** The address the page is at: its tab lives in the search. */
  at = "/",
): Promise<string> {
  const client = new QueryClient({
    defaultOptions: { queries: { enabled: false, retry: false, staleTime: Infinity } },
  });
  client.setQueryData(["auth", "me"], { id: 1, role: "USER" });
  seed?.(client);
  const nav = globalThis.navigator as { language?: string } | undefined;
  const stub = nav !== undefined && typeof nav.language !== "string";
  if (stub) Object.defineProperty(nav, "language", { value: "es-ES", configurable: true });
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <QueryClientProvider client={client}>
          <AuthProvider>{node}</AuthProvider>
        </QueryClientProvider>
      ),
    }),
    history: createMemoryHistory({ initialEntries: [at] }),
  });
  try {
    await router.load();
    return renderToStaticMarkup(<RouterProvider router={router} />);
  } finally {
    if (stub) delete (nav as { language?: string }).language;
  }
}
