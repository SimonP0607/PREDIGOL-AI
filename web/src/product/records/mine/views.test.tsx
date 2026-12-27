/// <reference types="bun" />
/**
 * The three blocks of Mis picks (UX-512): what is still to play goes first, the one being played before the one that starts soonest; how
 * the reader does counts only his own, never a card at zero, with PrediGol's in a line; what is over goes by days, a parlay in a line.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import type { PicksSummary, PicksTally } from "@/lib/api/v1/types_mypicks";
import type {
  History,
  HistoryGroup,
  MatchRef,
  UserParlay,
  UserParlayLeg,
  UserPick,
} from "@/lib/api/v1/types_records";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { NothingYet } from "../MyPicksPage";
import { PicksDetail, PicksSummaryBlock } from "../PicksSummary";
import { SlipProvider } from "../slip";
import { DoneParlaysView, DonePicksView } from "./Finished";
import { HowYouDoView } from "./HowYouDo";
import { OPEN_SHOWN, OpenView } from "./OpenRecords";

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => setTimeZone("UTC"));

async function draw(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <AuthContextForTests.Provider value={{ user: null } as never}>
          <QueryClientProvider client={new QueryClient()}>
            <SlipProvider>{node}</SlipProvider>
          </QueryClientProvider>
        </AuthContextForTests.Provider>
      ),
    }),
    history: createMemoryHistory({ initialEntries: ["/my-picks"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

/** The words a reader sees, in a line. */
const words = (html: string) =>
  html
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replaceAll("&#x27;", "'")
    .replace(/[\s\u00a0\u202f\u2060]+/g, " ")
    .trim();
const count = (html: string, mark: string) => html.split(`data-testid="${mark}"`).length - 1;

const HOUR = 3_600_000;
const soon = (hours: number) => new Date(Date.now() + hours * HOUR).toISOString();
const match = (fixture_id: number, patch: Partial<MatchRef> = {}): MatchRef => ({
  fixture_id,
  kickoff_at: soon(30),
  status_group: "scheduled",
  status_short: "NS",
  phase: "scheduled",
  competition: { id: 1, name: "Liga de prueba", country: "", logo_url: null, flag_url: null },
  home: { id: 1, name: `Local ${fixture_id}`, logo_url: "/media/teams/1.png" },
  away: { id: 2, name: `Visita ${fixture_id}`, logo_url: "/media/teams/2.png" },
  score_home: null,
  score_away: null,
  ...patch,
});
const live = (id: number) =>
  match(id, {
    kickoff_at: soon(-1),
    status_short: "1H",
    status_group: "live",
    phase: "live",
    live_minute: 38,
    live_home: 0,
    live_away: 1,
  });
const over = (id: number, kickoff_at: string, h = 1, a = 0) =>
  match(id, {
    kickoff_at,
    status_short: "FT",
    status_group: "finished",
    phase: "finished",
    score_home: h,
    score_away: a,
  });
const parlay = (id: number, m: MatchRef, patch: Partial<UserParlay> = {}): UserParlay => ({
  id,
  name: `Parlay ${id}`,
  created_at: "2030-01-01T15:00:00Z",
  combined_odds: "3.42",
  status: "READY",
  profit_units: null,
  settled_at: null,
  warnings: [],
  legs: [
    {
      leg_no: 1,
      match: m,
      market_key: "1X2",
      selection: "Home",
      line: "0",
      odds: "1.85",
      status: "PENDING",
      odds_source: "shown",
      odds_captured_at: "2030-01-01T15:00:00Z",
    } satisfies UserParlayLeg,
  ],
  ...patch,
});
const pick = (id: number, m: MatchRef, patch: Partial<UserPick> = {}): UserPick =>
  ({
    id,
    match: m,
    market_key: "OU",
    selection: "Over",
    line: "2.5",
    origin: "market",
    pick_id: null,
    odds: "1.900",
    bookmaker: "Casa Uno",
    price_at: "2030-01-01T15:00:00Z",
    user_odds: null,
    saved_at: "2030-01-01T15:00:00Z",
    status: "PENDING",
    profit_units: null,
    settled_at: null,
    snapshot: { saved_at: "2030-01-01T15:00:00Z", price: null, pick: null },
    ...patch,
  }) as unknown as UserPick;

describe("«Por jugar»", () => {
  test("the one being played goes first, then the ones that start soonest; the rest, one tap away", async () => {
    const list = [
      parlay(1, match(1, { kickoff_at: soon(40) })),
      parlay(2, match(2, { kickoff_at: soon(3) })),
      parlay(3, live(3), { status: "ACTIVE" }),
      parlay(4, match(4, { kickoff_at: soon(20) })),
      parlay(5, match(5, { kickoff_at: soon(50) })),
    ];
    const html = await draw(<OpenView picks={[]} parlays={list} />);
    const names = [...html.matchAll(/data-testid="my-parlay-name">([^<]*)</g)].map((m) => m[1]);
    expect(names).toEqual(["Parlay 3", "Parlay 2", "Parlay 4", "Parlay 1"]);
    expect(names).toHaveLength(OPEN_SHOWN);
    expect(words(html)).toContain("Ver 1 parlay más");
    expect(count(html, "open-picks")).toBe(0);
  });

  test("a pick says no label for what everything here is: his, and pending; PrediGol's says whose it is", async () => {
    const html = await draw(
      <OpenView
        picks={[
          pick(1, match(1)),
          pick(2, live(2)),
          pick(3, match(3, { kickoff_at: soon(2) }), { origin: "predigol_pick" } as never),
        ]}
        parlays={[]}
      />,
    );
    const rows = [...html.matchAll(/data-fixture-id="(\d+)"/g)].map((m) => m[1]);
    expect(rows).toEqual(["2", "3", "1"]);
    expect(count(html, "origin-mine")).toBe(0);
    expect(count(html, "origin-predigol")).toBe(1);
    expect(count(html, "result-badge")).toBe(0);
    const said = words(html);
    expect(said).not.toContain("Pendiente");
    expect(said).toContain("Local 2 0–1 Visita 2 1,90 38'");
    // only a match that has not begun can have its odds noted or be taken out
    expect(count(html, "saved-pick-odds")).toBe(2);
    expect(count(html, "saved-pick-remove")).toBe(2);
  });
});

const none: HistoryGroup = {
  total: 0,
  pending: 0,
  won: 0,
  lost: 0,
  push: 0,
  void: 0,
  hit_rate: null,
  staked_units: "0",
  profit_units: null,
  roi: null,
  margin: null,
  conclusive: false,
};
const history = (groups: Partial<History["groups"]>): History =>
  ({
    period: "30d",
    timezone: "America/Bogota",
    since: "2030-01-01T05:00:00Z",
    until: "2030-01-31T05:00:00Z",
    evaluation_mode: false,
    min_sample: 25,
    conclusive: 100,
    groups: {
      predigol_picks: none,
      my_picks: none,
      predigol_parlays: none,
      my_parlays: none,
      ...groups,
    },
  }) as unknown as History;

describe("«Cómo vas»", () => {
  test("a reader who only builds parlays sees his parlays, and no card at zero", async () => {
    const html = await draw(
      <HowYouDoView
        period="30d"
        history={history({
          my_parlays: {
            ...none,
            total: 62,
            pending: 3,
            won: 10,
            lost: 49,
            staked_units: "59",
            hit_rate: 10 / 59,
            profit_units: "9.02",
            roi: 0.153,
            margin: 0.13,
          },
        })}
      />,
    );
    const said = words(html);
    expect(count(html, "history-my_picks")).toBe(0);
    expect(said).toContain("10 de 59 ganados");
    expect(said).toContain("+9,02 unidades");
    expect(said).toContain("17 % de acierto");
    expect(said).toContain("rentabilidad +15,3 %");
    expect(said).toContain(
      "Con 59 terminados todavía no se puede concluir: solo por suerte, la rentabilidad se mueve ±13 puntos.",
    );
    expect(said).toContain("Ver día a día");
    // nothing of PrediGol is over in those days: only the way to its own page
    expect(count(html, "history-ours")).toBe(0);
    expect(said).toContain("Cómo le va a PrediGol");
  });

  test("below the sample only the counts, never a return; the charts wait too", async () => {
    const html = await draw(
      <HowYouDoView
        period="7d"
        history={history({
          my_picks: { ...none, total: 4, won: 2, lost: 1, void: 1, staked_units: "3" },
        })}
      />,
    );
    const said = words(html);
    expect(said).toContain("2 de 3 ganados");
    expect(said).toContain("1 devuelto o anulado");
    expect(said).toContain("Con 3 terminados es pronto");
    expect(count(html, "history-my_picks-roi")).toBe(0);
    expect(count(html, "history-my_picks-days")).toBe(0);
    // by market, league and odds: asked for only when it is opened
    expect(count(html, "mypicks-breakdown")).toBe(1);
  });

  test("PrediGol's own of the same days in a line; nothing over of the reader, in words", async () => {
    const html = await draw(
      <HowYouDoView
        period="all"
        history={history({
          my_picks: { ...none, total: 2, pending: 2 },
          predigol_picks: { ...none, total: 9, won: 5, lost: 4 },
          predigol_parlays: { ...none, total: 4, won: 1, lost: 3 },
        })}
      />,
    );
    const said = words(html);
    expect(said).toContain("No terminó ninguno en estos días.");
    expect(said).toContain("PrediGol, desde que empezó: 1 de 4 parlays · 5 de 9 picks");
  });
});

describe("«Terminados»", () => {
  test("the parlays by the day they were saved, a line each; why one lost selection loses it, said once", async () => {
    const lost = (id: number, at: string) =>
      parlay(id, over(id, at), {
        status: "LOST",
        created_at: at,
        profit_units: "-1.00",
        settled_at: at,
      });
    const html = await draw(
      <DoneParlaysView
        parlays={[
          lost(3, "2029-12-30T20:00:00Z"),
          lost(2, "2029-12-30T15:00:00Z"),
          lost(1, "2029-12-29T15:00:00Z"),
        ]}
      />,
    );
    expect(count(html, "my-parlays-day")).toBe(2);
    expect(count(html, "my-parlay")).toBe(3);
    expect(words(html).match(/una sola selección perdida lo pierde completo/g)).toHaveLength(1);
    // no way to take one out: what is over stays
    expect(count(html, "my-parlay-remove")).toBe(0);
  });

  test("the picks by the day of their match, with how each ended and what its odds were worth", async () => {
    const html = await draw(
      <DonePicksView
        picks={[
          pick(1, over(1, "2029-12-30T20:00:00Z", 2, 1), {
            status: "WIN",
            profit_units: "0.90",
            p_close: "0.5464",
            line_value: "0.038",
          }),
          pick(2, over(2, "2029-12-29T20:00:00Z", 0, 0), {
            status: "LOSS",
            profit_units: "-1.00",
            user_odds: "2.050",
          }),
        ]}
      />,
    );
    expect(count(html, "saved-picks-day")).toBe(2);
    const said = words(html);
    expect(said).toContain("Local 1 2–1 Visita 1");
    expect(said).toContain("+0,90 u");
    // the mark, the units, where the odds come from and what they were worth at kick-off
    expect(html).toContain('data-testid="result-badge" data-status="WIN"');
    expect(said).toContain("En Casa Uno Al empezar valía 1,83");
    // the odds that count are his, once he wrote them down
    expect(said).toContain("2,05 −1,00 u A tu cuota");
    expect(count(html, "saved-pick-remove")).toBe(0);
  });
});

const tally = (patch: Partial<PicksTally>): PicksTally => ({
  total: 0,
  pending: 0,
  won: 0,
  lost: 0,
  half_won: 0,
  half_lost: 0,
  push: 0,
  void: 0,
  settled: 0,
  units: null,
  roi: null,
  margin: null,
  hit_rate: null,
  sample: "counts_only",
  ...patch,
});
const summary = (patch: Partial<PicksSummary> = {}): PicksSummary =>
  ({
    timezone: "America/Bogota",
    min_sample: 25,
    conclusive: 100,
    filter: { active: 1 },
    tally: tally({ total: 31, pending: 1, won: 16, lost: 12, push: 2, settled: 30 }),
    markets: [
      {
        market: "OU",
        ...tally({ total: 27, won: 14, lost: 13, settled: 27, units: "3.10", roi: "0.1148" }),
        sample: "inconclusive",
      },
      { market: "BTTS", ...tally({ total: 3, won: 2, lost: 1, settled: 3 }) },
      { market: "1X2", ...tally({ total: 1, pending: 1 }) },
      { market: "DC", ...tally({ total: 1, void: 1 }) },
    ],
    competitions: [],
    bands: [],
    line_value: {
      version: "clv-v1",
      since: "2026-10-25",
      n: 27,
      mean: "0.0214",
      positive: "0.5833",
      minutes: 6,
    },
    options: { markets: [], competitions: [] },
    definitions: [],
    ...patch,
  }) as unknown as PicksSummary;

describe("what the picks add up to", () => {
  test("by market: each row with its own sample; one with only matches to come is not a row", async () => {
    const html = await draw(<PicksDetail s={summary()} />);
    expect(count(html, "mypicks-breakdown-market")).toBe(3);
    const said = words(html);
    expect(said).toContain("14 de 27 ganados · +3,10 u · rentabilidad +11,5 %");
    // below the sample, the count alone
    expect(said).toMatch(/2 de 3 ganados(?! ·)/);
    expect(said).toContain("1 devuelto o anulado");
    expect(said).toContain(
      "Pagaban, de media, un 2,1 % más que la cuota justa al empezar el partido. En 58 de cada 100 la tuya era mejor.",
    );
  });

  test("worse odds than the fair ones say so; too few, from how many they are told", async () => {
    const lv = summary().line_value;
    const at = async (patch: Partial<typeof lv>) =>
      words(await draw(<PicksDetail s={summary({ line_value: { ...lv, ...patch } })} />));
    expect(await at({ mean: "-0.0308", positive: "0.31" })).toContain(
      "Pagaban, de media, un 3,1 % menos que la cuota justa",
    );
    expect(await at({ n: 4, mean: null, positive: null })).toContain(
      "Desde 25 picks te decimos si las tomas mejores o peores que la justa. Llevas 4.",
    );
    expect(await at({ n: 0, mean: null, positive: null })).not.toContain("Tus cuotas");
  });

  test("under a filter: what is over adds up, and what is still to play is not counted", async () => {
    const said = words(await draw(<PicksSummaryBlock summary={summary()} />));
    expect(said).toContain("Tus picks con estos filtros");
    expect(said).toContain("30 picks: 16 ganados · 12 perdidos · 2 devueltos");
    expect(said).not.toContain("por jugar");
  });
});

test("who has kept nothing yet is told what the page is for, with where to begin", async () => {
  const html = await draw(<NothingYet />);
  const said = words(html);
  expect(said).toContain("Guarda tus picks y mira cómo te va");
  expect(html).toContain('href="/matches"');
  expect(html).toContain('href="/picks"');
  expect(count(html, "build-parlay")).toBe(1);
});
