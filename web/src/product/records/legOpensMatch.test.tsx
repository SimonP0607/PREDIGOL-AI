/// <reference types="bun" />
/**
 * A selection of a parlay opens its match wherever a parlay is drawn (UX-490): in «Mis parlays» its match was plain text, and the
 * reader had to go and look for it in Partidos. Once settled it opens on how the match ended, as a saved pick does.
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
import type {
  MatchRef,
  ParlayRecord,
  ResultStatus,
  UserParlay,
  UserParlayLeg,
} from "@/lib/api/v1/types_records";
import { ParlayOfDayCompact } from "@/product/picks/ParlayOfDayCompact";
import { UserParlayCard } from "./MyPicksPage";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

const match = (fixture_id: number): MatchRef => ({
  fixture_id,
  kickoff_at: "2030-01-02T20:00:00Z",
  status_group: "scheduled",
  status_short: "NS",
  phase: "scheduled",
  competition: { id: 1, name: "Liga de prueba", country: "", logo_url: null, flag_url: null },
  home: { id: 1, name: `Local ${fixture_id}`, logo_url: null },
  away: { id: 2, name: `Visita ${fixture_id}`, logo_url: null },
  score_home: null,
  score_away: null,
});

const mine = (leg_no: number, fixture_id: number, status: ResultStatus): UserParlayLeg => ({
  leg_no,
  match: match(fixture_id),
  market_key: "1X2",
  selection: "Home",
  line: "0",
  odds: "1.85",
  status,
  odds_source: "shown",
  odds_captured_at: "2030-01-01T15:00:00Z",
});

const parlay = (legs: UserParlayLeg[]): UserParlay => ({
  id: 9,
  name: "Mi parlay de prueba",
  created_at: "2030-01-01T15:00:00Z",
  combined_odds: "3.42",
  status: "READY",
  profit_units: null,
  settled_at: null,
  warnings: [],
  legs,
});

async function draw(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <AuthContextForTests.Provider value={{ user: null } as never}>
          <QueryClientProvider client={new QueryClient()}>{node}</QueryClientProvider>
        </AuthContextForTests.Provider>
      ),
    }),
    history: createMemoryHistory({ initialEntries: ["/my-picks"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

/** Each link with this mark: where it goes and the words on it. */
function links(html: string, mark: string): { to: string; words: string }[] {
  const found = html.match(new RegExp(`<a [^>]*data-testid="${mark}"[^>]*>.*?</a>`, "gs")) ?? [];
  return found.map((a) => ({
    to: /href="([^"]*)"/.exec(a)?.[1] ?? "",
    words: a
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim(),
  }));
}

describe("a selection of a saved parlay", () => {
  test("opens its match, with the selection and the match inside the link", async () => {
    const html = await draw(
      <UserParlayCard parlay={parlay([mine(1, 101, "PENDING"), mine(2, 102, "PENDING")])} />,
    );
    const found = links(html, "my-parlay-match");
    expect(found.map((l) => l.to)).toEqual(["/matches/101", "/matches/102"]);
    expect(found[0]?.words).toContain("Gana Local 101");
    expect(found[0]?.words).toContain("Local 101 – Visita 101");
  });

  test("once settled, opens on how its match ended", async () => {
    const html = await draw(
      <UserParlayCard parlay={parlay([mine(1, 101, "WIN"), mine(2, 102, "PENDING")])} />,
    );
    expect(links(html, "my-parlay-match").map((l) => l.to)).toEqual([
      "/matches/101#postmatch",
      "/matches/102",
    ]);
  });
});

test("the parlay of the day, as Inicio and the side of Picks draw it, opens each match too", async () => {
  const leg = (n: number, fixture_id: number) => ({
    ...mine(n, fixture_id, "PENDING"),
    pick_id: n,
    odds: "1.85",
  });
  const day = {
    ...parlay([]),
    p_all_low: "0.31",
    legs: [leg(1, 201), leg(2, 202)],
  } as unknown as ParlayRecord;
  const found = links(
    await draw(<ParlayOfDayCompact parlay={day} evaluation={false} />),
    "compact-leg-match",
  );
  expect(found).toEqual([
    { to: "/matches/201", words: "Gana Local 201 Local 201 – Visita 201" },
    { to: "/matches/202", words: "Gana Local 202 Local 202 – Visita 202" },
  ]);
});
