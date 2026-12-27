/// <reference types="bun" />
/**
 * The card of a parlay PrediGol recorded (sheet L01; UX-513): how it is going and its total odds first, each selection in view with its match
 * and why it is there, and how likely it is that all of them are right. Its rows read as the reader's own in Mis picks.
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
import type { MatchRef, ParlayRecord, ParlayRecordLeg } from "@/lib/api/v1/types_records";
import { ParlayRecordCard } from "./ParlayRecordCard";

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
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const MINUTE = 60_000;
let next = 700;

function match(over: Partial<MatchRef>): MatchRef {
  return {
    fixture_id: next++,
    kickoff_at: new Date(Date.now() + 3 * 60 * MINUTE).toISOString(),
    status_group: "scheduled",
    status_short: "NS",
    phase: "scheduled",
    competition: {
      id: 1,
      name: "Liga BetPlay",
      country: "Colombia",
      logo_url: null,
      flag_url: null,
    },
    home: { id: 1, name: "Nacional", logo_url: null },
    away: { id: 2, name: "Millonarios", logo_url: null },
    score_home: null,
    score_away: null,
    ...over,
  };
}

function leg(n: number, status: ParlayRecordLeg["status"], m: MatchRef): ParlayRecordLeg {
  return {
    leg_no: n,
    pick_id: 5000 + n,
    match: m,
    market_key: "OU",
    selection: "Over",
    line: "2.5",
    odds: "1.85",
    bookmaker: null,
    p_model: "0.6100",
    p_low: "0.5600",
    p_market: "0.5300",
    ev: "0.1200",
    status,
    why: null,
  };
}

function parlay(legs: ParlayRecordLeg[]): ParlayRecord {
  return {
    id: 1,
    kind: "daily",
    day: "2026-11-10",
    source: "qualified",
    rule_version: "parlay-v1",
    status: "ACTIVE",
    min_legs: 2,
    max_legs: 4,
    window_from: new Date(Date.now() - 60 * MINUTE).toISOString(),
    window_to: new Date(Date.now() + 6 * 60 * MINUTE).toISOString(),
    combined_odds: "5.20",
    p_all_low: "0.1800",
    expected_log_growth: null,
    ready_at: null,
    settled_at: null,
    profit_units: null,
    legs,
  };
}

const LIVE = (): MatchRef =>
  match({
    kickoff_at: new Date(Date.now() - 4 * MINUTE).toISOString(),
    status_group: "live",
    status_short: "1H",
    phase: "live",
    live_minute: 4,
    live_home: 0,
    live_away: 0,
  });

const OVER = (): MatchRef =>
  match({
    kickoff_at: new Date(Date.now() - 115 * MINUTE).toISOString(),
    status_group: "finished",
    status_short: "FT",
    phase: "finished",
    score_home: 1,
    score_away: 0,
  });

const row = (markup: string, n: number): string =>
  markup.match(/<li\b[^>]*data-testid="parlay-leg"[\s\S]*?<\/li>/g)?.[n] ?? "";

const card = (p: ParlayRecord, kind: "daily" | "multiday" = "daily") =>
  html(<ParlayRecordCard kind={kind} parlay={p} />);

describe("the card of PrediGol's parlay", () => {
  const two = () => [leg(1, "PENDING", match({})), leg(2, "PENDING", match({}))];

  test("its name, how many selections and the total odds come before the selections; the chance of all of them, after", async () => {
    const markup = await card(parlay(two()));
    const at = (id: string) => markup.indexOf(`data-testid="${id}"`);
    expect(at("parlay-combined-odds")).toBeGreaterThan(-1);
    expect(at("parlay-combined-odds")).toBeLessThan(at("parlay-legs"));
    expect(at("parlay-legs")).toBeLessThan(at("parlay-all"));
    const said = text(markup);
    expect(said).toContain("Parlay del día 2 selecciones");
    expect(said).toContain("5,20 Cuota total");
    expect(said).toContain("Que acierten todas 18 %");
    // the figures of a statistics book stay out of it
    expect(said).not.toMatch(/VE|valor esperado|combinada|estimada/);
  });

  test("the selections are never folded: only why each one is there is one tap away", async () => {
    const markup = await card(parlay(two()));
    expect(markup.match(/data-testid="parlay-leg"/g)).toHaveLength(2);
    expect(markup.match(/<details/g)).toHaveLength(2);
    expect(markup.match(/data-testid="leg-why"/g)).toHaveLength(2);
    // before its match the odds are chosen as in Cuotas, and the row says when it starts
    expect(row(markup, 0)).toContain("selectable-price");
    expect(text(row(markup, 0))).toMatch(/\d{1,2}:\d{2}/);
    expect(row(markup, 0)).toContain('href="/matches/');
  });

  test("a selection in play says its score and its minute; its odds are no longer to be chosen", async () => {
    const markup = await card(parlay([leg(1, "PENDING", LIVE()), leg(2, "PENDING", match({}))]));
    const said = text(row(markup, 0));
    expect(said).toContain("Nacional 0–0 Millonarios");
    expect(said).toContain("4'");
    expect(row(markup, 0)).not.toContain("selectable-price");
  });

  test("once it ended each selection says how it ended, and the card what it left", async () => {
    const markup = await card({
      ...parlay([leg(1, "WIN", OVER()), leg(2, "LOSS", OVER())]),
      status: "LOST" as const,
      profit_units: "-1.00",
      settled_at: new Date(Date.now() - 60 * MINUTE).toISOString(),
    });
    expect(markup.match(/data-testid="parlay-leg-mark"/g)).toHaveLength(2);
    const said = text(markup);
    expect(said).toContain("1 de 2 acertadas");
    expect(said).toContain("Perdido");
    expect(said).toMatch(/[−-]1,00/);
    // how it ended is what its match opens on
    expect(row(markup, 0)).toContain("#postmatch");
  });

  test("one over several days goes by days, every selection in view", async () => {
    const day = (d: number) =>
      match({ kickoff_at: new Date(Date.UTC(2026, 10, d, 20, 0, 0)).toISOString() });
    const markup = await card(
      {
        ...parlay([
          leg(1, "PENDING", day(27)),
          leg(2, "PENDING", day(28)),
          leg(3, "PENDING", day(28)),
        ]),
        kind: "multiday" as const,
      },
      "multiday",
    );
    expect(markup.match(/data-testid="parlay-day"/g)).toHaveLength(2);
    expect(markup.match(/data-testid="parlay-leg"/g)).toHaveLength(3);
    expect(markup).not.toMatch(/<details\b[^>]*data-testid="parlay-day"/);
    // nothing of it is decided yet: from when to when is in its header, and there is no «0 de 3»
    expect(text(markup)).toContain("3 selecciones · vie, 27 nov – sáb, 28 nov");
    expect(markup).not.toContain('data-testid="parlay-progress"');
  });
});
