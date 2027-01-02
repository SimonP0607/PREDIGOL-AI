/// <reference types="bun" />
/**
 * A parlay of the reader (Mis picks, UX-512): open, how it is going in a line and its prices' moment said once; over, how many selections it
 * got right, never counting one given back - and while some are still to play, how many it missed (sheet L05, UX-479).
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
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { MatchRef, UserParlay, UserParlayLeg } from "@/lib/api/v1/types_records";
import { parlayAnchor, parlayOf } from "./anchor";
import { DoneParlayRow, OpenParlayCard } from "./ParlayCard";
import { hitText } from "./parlayText";

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => setTimeZone("UTC"));

const legs = (...states: Array<UserParlayLeg["status"]>) =>
  states.map((status, i) => ({ leg_no: i + 1, status }));
const lost = (...states: Array<UserParlayLeg["status"]>) =>
  ({ status: "LOST", legs: legs(...states) }) as unknown as UserParlay;

describe("how many selections a parlay that is over got right", () => {
  test("every one played: how many it got right; one given back is not one of them", () => {
    expect(hitText(lost("WIN", "WIN", "LOSS", "WIN"))).toBe("Acertó 3 de 4");
    expect(hitText(lost("WIN", "LOSS", "PUSH"))).toBe("Acertó 1 de 3");
    expect(hitText({ ...lost("WIN", "WIN"), status: "WON" })).toBe("Acertó 2 de 2");
  });

  test("one lost and two still to play: how many it missed", () => {
    expect(hitText(lost("LOSS", "PENDING", "PENDING"))).toBe("Falló 1 de 3");
    setLocale("en");
    expect(hitText(lost("LOSS", "PENDING"))).toBe("Missed 1 of 2");
  });
});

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
const leg = (leg_no: number, m: MatchRef, patch: Partial<UserParlayLeg> = {}): UserParlayLeg => ({
  leg_no,
  match: m,
  market_key: "1X2",
  selection: "Home",
  line: "0",
  odds: "1.85",
  status: "PENDING",
  odds_source: "shown",
  odds_captured_at: "2030-01-01T15:00:00Z",
  ...patch,
});
const parlay = (list: UserParlayLeg[], patch: Partial<UserParlay> = {}): UserParlay => ({
  id: 9,
  name: "Mi parlay de prueba",
  created_at: "2030-01-01T15:00:00Z",
  combined_odds: "3.42",
  status: "READY",
  profit_units: null,
  settled_at: null,
  warnings: [],
  legs: list,
  ...patch,
});

async function draw(node: ReactNode, limited = false): Promise<string> {
  const user = limited ? { membership: { limited: true } } : null;
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <AuthContextForTests.Provider value={{ user } as never}>
          <QueryClientProvider client={new QueryClient()}>{node}</QueryClientProvider>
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
    .replace(/[\s\u00a0\u2060]+/g, " ")
    .trim();
const count = (html: string, mark: string) => html.split(`data-testid="${mark}"`).length - 1;

describe("a parlay still to be decided", () => {
  test("before its first match: when it starts, its total odds and the moment of its prices, said once", async () => {
    const html = await draw(
      <OpenParlayCard parlay={parlay([leg(1, match(1)), leg(2, match(2))])} />,
    );
    const said = words(html);
    expect(said).toContain("Empieza ");
    expect(said).toContain("3,42 cuota total");
    expect(said.match(/Cuotas de/g)).toHaveLength(1);
    expect(count(html, "my-parlay-remove")).toBe(1);
    // nothing has been played: there is no progress to draw
    expect(count(html, "my-parlay-progress")).toBe(0);
    // no selection repeats that the parlay is waiting
    expect(said).not.toContain("Pendiente");
  });

  test("several of one match go under its name, with what they pay together; another match, as always (UX-650)", async () => {
    const m = match(1);
    const three = [
      leg(1, m),
      leg(2, m, { market_key: "OU", selection: "Over", line: "2.5", odds: "1.80" }),
      leg(3, match(2)),
    ];
    const pair = {
      legs: [1, 2],
      odds: "2.60",
      sold_by: null,
      multiplied_odds: "3.33",
      p: "0.34",
      multiplied_p: "0.28",
      measured: true,
    };
    const html = await draw(<OpenParlayCard parlay={parlay(three, { together: [pair] })} />);
    expect(count(html, "my-parlay-leg")).toBe(3);
    expect(count(html, "my-parlay-same-match")).toBe(1);
    // each match opens once
    expect(count(html, "my-parlay-match")).toBe(2);
    expect(words(html)).toMatch(
      /Local 1 – Visita 1 .*1 Gana Local 1 1,85 2 Más de 2,5 goles 1,80 Juntas cerca de 2,60 3 Gana Local 2/,
    );
    // one given back changes what the others pay: it is not said
    const back = [{ ...three[0]!, status: "VOID" as const }, ...three.slice(1)];
    expect(
      count(
        await draw(<OpenParlayCard parlay={parlay(back, { together: [pair] })} />),
        "joint-odds",
      ),
    ).toBe(0);
    // kept before it was counted so: under their match all the same, and nothing of what they pay
    const before = await draw(<OpenParlayCard parlay={parlay(three)} />);
    expect(count(before, "my-parlay-same-match")).toBe(1);
    expect(count(before, "joint-odds")).toBe(0);
  });

  test("prices read at two moments say from when to when", async () => {
    const two = [leg(1, match(1)), leg(2, match(2), { odds_captured_at: "2030-01-01T18:30:00Z" })];
    expect(words(await draw(<OpenParlayCard parlay={parlay(two)} />))).toMatch(
      /Cuotas leídas entre .+ y .+\./,
    );
  });

  test("while one of its matches is played: its minute and score, and how many it has got right", async () => {
    const live = match(2, {
      kickoff_at: soon(-1),
      status_short: "2H",
      status_group: "live",
      phase: "live",
      live_minute: 61,
      live_home: 1,
      live_away: 0,
    });
    const over = match(1, {
      kickoff_at: soon(-5),
      status_short: "FT",
      status_group: "finished",
      phase: "finished",
      score_home: 2,
      score_away: 0,
    });
    const html = await draw(
      <OpenParlayCard
        parlay={parlay([leg(1, over, { status: "WIN" }), leg(2, live)], { status: "ACTIVE" })}
      />,
    );
    const said = words(html);
    expect(said).toContain("En juego · 1 de 2 acertadas");
    expect(said).toContain("1–0");
    expect(said).toContain("61");
    expect(count(html, "my-parlay-progress")).toBe(1);
    // it has begun: it can no longer be taken out
    expect(count(html, "my-parlay-remove")).toBe(0);
  });

  test("a match over and not settled yet says so, never «en vivo»", async () => {
    const over = match(1, {
      kickoff_at: soon(-3),
      status_short: "FT",
      status_group: "finished",
      phase: "finished",
      score_home: 2,
      score_away: 1,
    });
    const said = words(
      await draw(<OpenParlayCard parlay={parlay([leg(1, over)], { status: "ACTIVE" })} />),
    );
    expect(said).toContain("Por confirmar · 0 de 1 acertada");
    expect(said).toContain("Local 1 2–1 Visita 1 1,85 Por confirmar");
    expect(said).not.toContain("En juego");
  });

  test("an account that only reads cannot take it out", async () => {
    const html = await draw(<OpenParlayCard parlay={parlay([leg(1, match(1))])} />, true);
    expect(count(html, "my-parlay-remove")).toBe(0);
  });
});

test("a parlay that is over is one line; its selections are one tap away, each marked with how it ended", async () => {
  const over = (n: number, h: number, a: number) =>
    match(n, {
      kickoff_at: "2029-12-30T20:00:00Z",
      status_short: "FT",
      status_group: "finished",
      phase: "finished",
      score_home: h,
      score_away: a,
    });
  const html = await draw(
    <DoneParlayRow
      parlay={parlay(
        [leg(1, over(1, 2, 0), { status: "WIN" }), leg(2, over(2, 0, 1), { status: "LOSS" })],
        { status: "LOST", profit_units: "-1.00", settled_at: "2029-12-30T22:00:00Z", name: null },
      )}
    />,
  );
  const [line = "", inside = ""] = html.split("</summary>");
  expect(words(line)).toContain("Parlay de 2 selecciones Perdido · Acertó 1 de 2");
  expect(words(line)).toContain("3,42 −1,00 u");
  expect(line).not.toContain("my-parlay-match");
  expect(count(inside, "my-parlay-match")).toBe(2);
  expect(inside).toContain('data-status="WIN"');
  expect(words(inside)).toContain("Local 1 2–0 Visita 1");
  // closed until the reader opens it
  expect(html).not.toContain("<details open");
});

test("the notice of how a parlay ended opens that parlay, not a list to look for it in (UX-517)", async () => {
  expect(parlayOf(parlayAnchor(7))).toBe(7);
  expect(parlayOf("#parlay-12")).toBe(12);
  for (const other of ["", "parlays", "parlay-", "parlay-12x", "parlay--1", "postmatch"])
    expect(parlayOf(other)).toBeNull();
  const done = parlay([leg(1, match(1), { status: "LOSS" })], { status: "LOST" });
  const html = await draw(<DoneParlayRow parlay={done} named />);
  expect(html).toContain(`id="${parlayAnchor(done.id)}"`);
  expect(html).toMatch(/<details[^>]* open=""/);
});
