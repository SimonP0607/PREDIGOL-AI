/// <reference types="bun" />
/**
 * «Mi parlay» with one selection (UX-487): it is kept in Mis picks from the sheet and from the panel of a desk, where a
 * parlay's name and «Guardar parlay» come back with the second one.
 */
import { describe, expect, test } from "bun:test";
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
import type { ParlayValidation } from "@/lib/api/v1/types_records";
import type { SlipLeg } from "./model";
import { SlipCard } from "./SlipCard";
import { SlipContents } from "./SlipContents";
import { SlipContext, type SlipValue } from "./slipContext";

setLocale("es");

const leg = (fixture_id: number, market_key: SlipLeg["market_key"] = "1X2"): SlipLeg => ({
  key: `${fixture_id}|${market_key}|Home|0`,
  fixture_id,
  market_key,
  selection: "Home",
  line: "0",
  home: `Local ${fixture_id}`,
  away: `Visita ${fixture_id}`,
  kickoff_at: "2030-01-02T20:00:00Z",
  odds: "2.05",
  bookmaker: "Casa Dos",
});

const value = (legs: SlipLeg[]): SlipValue => ({
  legs,
  has: () => false,
  toggle: () => undefined,
  remove: () => undefined,
  clear: () => undefined,
  load: () => undefined,
  undo: null,
  restore: () => undefined,
  open: true,
  setOpen: () => undefined,
  panel: null,
  registerPanel: () => () => undefined,
});

/** The server's check of these legs: PrediGol's own probability for the first, or none. */
const check = (legs: SlipLeg[], over: Partial<ParlayValidation>, p_model: string | null) => ({
  data: {
    ok: legs.length > 1,
    errors: legs.length > 1 ? [] : [{ code: "leg_count", min: 2, max: 10, got: 1 }],
    warnings: [],
    legs: legs.map((l, i) => ({
      leg: i + 1,
      fixture_id: l.fixture_id,
      market_key: l.market_key,
      selection: l.selection,
      line: l.line,
      odds: "2.05",
      p_fair: "0.47",
      p_model: i === 0 ? p_model : "0.5",
    })),
    combined_odds: "2.05",
    fair_probability: "0.47",
    estimated_probability: "0.47",
    dependency: { level: "low", reasons: [] },
    ...over,
  },
});

async function draw(
  node: ReactNode,
  legs: SlipLeg[],
  over: Partial<ParlayValidation> = {},
  p_model: string | null = "0.5",
): Promise<string> {
  const client = new QueryClient();
  const body = legs.map((l) => ({
    fixture_id: l.fixture_id,
    market_key: l.market_key,
    selection: l.selection,
    line: l.line,
  }));
  client.setQueryData(["v1", "me", "validate", body], check(legs, over, p_model));
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <AuthContextForTests.Provider value={{ user: null } as never}>
          <QueryClientProvider client={client}>
            <SlipContext.Provider value={value(legs)}>{node}</SlipContext.Provider>
          </QueryClientProvider>
        </AuthContextForTests.Provider>
      ),
    }),
    history: createMemoryHistory({ initialEntries: ["/odds"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const sheet = <SlipContents name="" onName={() => undefined} />;
const button = (html: string) =>
  /<button[^>]*data-testid="slip-keep-one"[^>]*>/.exec(html)?.[0] ?? "";

describe("Mi parlay with one selection", () => {
  test("the sheet offers to keep it, and says nothing went wrong", async () => {
    const html = await draw(sheet, [leg(1)]);
    expect(html).toContain("Guardar en Mis picks");
    expect(html).toContain("Con dos o más selecciones armas un parlay.");
    expect(button(html)).not.toContain('disabled=""');
    expect(html).not.toContain("Un parlay necesita entre 2 y 10 selecciones.");
    expect(html).not.toContain('data-testid="slip-name"');
    expect(html).not.toContain('data-testid="slip-need-more"');
  });

  test("a selection the server does not take is not kept, and the reason stays", async () => {
    const html = await draw(sheet, [leg(1)], {
      errors: [
        { code: "leg_count", min: 2, max: 10, got: 1 },
        { code: "started", leg: 1 },
      ],
    });
    expect(button(html)).toContain('disabled=""');
    expect(html).toContain("Selección 1: el partido ya empezó.");
    expect(html).not.toContain("Un parlay necesita entre 2 y 10 selecciones.");
  });

  test("two selections are a parlay again: its name and «Guardar parlay»", async () => {
    const html = await draw(sheet, [leg(1), leg(2)]);
    expect(button(html)).toBe("");
    expect(html).toContain('data-testid="slip-name"');
    expect(html).toContain('data-testid="slip-save"');
  });

  test("a catalogue market's price is not of Mis picks: one more selection is asked for, as before", async () => {
    const html = await draw(sheet, [leg(1, "corners.total" as SlipLeg["market_key"])]);
    expect(button(html)).toBe("");
    expect(html).toContain("Agrega al menos 1 selección más");
  });

  test("the panel of a desk does the same", async () => {
    const one = await draw(<SlipCard />, [leg(1)]);
    expect(button(one)).not.toBe("");
    expect(one).not.toContain('data-testid="slip-card-save"');
    const two = await draw(<SlipCard />, [leg(1), leg(2)]);
    expect(button(two)).toBe("");
    expect(two).toContain('data-testid="slip-card-save"');
  });
});

describe("whose estimate it is", () => {
  test("PrediGol's when it has a figure for every selection", async () => {
    const html = await draw(sheet, [leg(1), leg(2)]);
    expect(html).toContain("Estimación de PrediGol, ajustada por la dependencia");
    expect(html).not.toContain("Usa la del mercado");
  });

  test("the market's where PrediGol has none: it says so", async () => {
    const html = await draw(sheet, [leg(1), leg(2)], {}, null);
    expect(html).toContain("Usa la del mercado donde falta la de PrediGol");
    expect(html).not.toContain("Estimación de PrediGol, ajustada");
  });
});
