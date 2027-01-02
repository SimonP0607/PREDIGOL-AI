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
import type { FavoritesView } from "@/lib/api/v1/types_favorites";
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
  /** The reader's houses and markets (UX-568); none by default. */
  mine: Pick<FavoritesView, "bookmakers" | "exchanges"> | null = null,
  /** Whether the server has answered yet. */
  answered = true,
): Promise<string> {
  const client = new QueryClient();
  if (mine) client.setQueryData(["me", "favorites"], mine);
  const body = legs.map((l) => ({
    fixture_id: l.fixture_id,
    market_key: l.market_key,
    selection: l.selection,
    line: l.line,
  }));
  if (answered) client.setQueryData(["v1", "me", "validate", body], check(legs, over, p_model));
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => (
        <AuthContextForTests.Provider value={{ user: mine ? { my_books: true } : null } as never}>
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
    expect(html).not.toContain("Un parlay lleva de 2 a 10 selecciones.");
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
    expect(html).toContain("Selección 1: su partido ya empezó.");
    expect(html).not.toContain("Un parlay lleva de 2 a 10 selecciones.");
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
    expect(html).toContain("Con 1 selección más, ya es un parlay.");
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

/** What the summary says, as a reader sees it. */
const said = (html: string) =>
  (/<section[^>]*data-testid="slip-summary"[\s\S]*?<\/section>/.exec(html)?.[0] ?? "")
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("what the figures of Mi parlay mean (UX-513)", () => {
  test("how many of every hundred would be right, and what they leave in the long run", async () => {
    const html = await draw(sheet, [leg(1), leg(2)], {
      combined_odds: "4.10",
      fair_probability: "0.22",
      estimated_probability: "0.2146",
      expected_value: "-0.12",
      risk: "moderate",
    });
    expect(said(html)).toContain("Cuota total 4,10");
    expect(said(html)).toContain("Que acierten todas 21,5 % según PrediGol 22,0 % según las casas");
    expect(said(html)).toContain("De cada 100 parlays así acertarían unos 21.");
    expect(said(html)).toContain("A la larga, por cada 100 apostados perderían 12.");
    expect(said(html)).toContain("Las selecciones no dependen unas de otras.");
    // the words of a statistics book stay out
    expect(said(html)).not.toMatch(/valor esperado|VE\b|estimad|combinad|ρ/i);
    expect(said(html)).not.toContain("usamos el de las casas");
  });

  test("under one of every hundred it is said in thousands; a gain, only if PrediGol's forecast is good", async () => {
    const html = await draw(sheet, [leg(1), leg(2)], {
      fair_probability: "0.0040",
      estimated_probability: "0.0042",
      expected_value: "0.05",
      risk: "very_high",
    });
    expect(said(html)).toContain("De cada mil parlays así acertarían unos 4.");
    expect(said(html)).toContain(
      "A la larga, por cada 100 apostados ganarían 5, si nuestro pronóstico es bueno.",
    );
    expect(said(html)).toContain("Riesgo muy alto");
  });

  test("the bookmakers' where PrediGol has no forecast: it says so", async () => {
    const html = await draw(sheet, [leg(1), leg(2)], {}, null);
    expect(said(html)).toContain("Donde PrediGol no tiene pronóstico, usamos el de las casas.");
  });

  test("which selections go together is named once, in the summary and not as an alert too", async () => {
    const html = await draw(sheet, [leg(1), leg(2)], {
      dependency: { level: "medium", reasons: ["measured_dependence"] },
      warnings: [{ code: "same_competition_day", legs: [1, 2], significant: true }],
    });
    expect(said(html)).toContain("Las selecciones 1 y 2 son de la misma competición y día");
    expect(html).not.toContain('data-testid="slip-issues"');
  });
});

describe("several of one match, which are one bet (IA-726, UX-649, UX-650)", () => {
  const legs = [leg(1), leg(1, "OU"), leg(2)];
  const together = [
    {
      legs: [1, 2],
      odds: "3.10",
      sold_by: null,
      multiplied_odds: "4.20",
      p: "0.30",
      multiplied_p: "0.23",
      measured: true,
    },
  ];
  const sameMatch = (html: string, id: string) =>
    (html.split(`data-testid="${id}"`)[1] ?? "")
      .replace(/<!-- -->/g, "")
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ");

  test("the card at a desk puts them under their match with what they pay together, and the total is the server's", async () => {
    const html = await draw(<SlipCard />, legs, { combined_odds: "6.36", together });
    expect(html).toMatch(/data-testid="slip-card-odds"[^>]*>6,36</);
    expect(html.match(/data-testid="slip-card-same-match"/g)).toHaveLength(1);
    // the match once, each with its house, and the subtotal
    const of = sameMatch(html, "slip-card-same-match");
    expect(of).toMatch(
      /^ ?[^L]*Local 1 – Visita 1 .*Casa Dos 2,05 .*Casa Dos 2,05 .*Juntas cerca de 3,10 /,
    );
    expect(html.match(/Local 1 – Visita 1</g)).toHaveLength(1);
    const asked = await draw(<SlipCard />, legs, {}, null, null, false);
    expect(asked).toMatch(/data-testid="slip-card-odds"[^>]*>calculando/);
    expect(sameMatch(asked, "slip-card-same-match")).toContain("Juntas calculando…");
    // of different matches it adds up by itself, as always
    const apart = await draw(<SlipCard />, [leg(1), leg(2)], {}, null, null, false);
    expect(apart).toMatch(/data-testid="slip-card-odds"[^>]*>4,20</);
    expect(apart).not.toContain("slip-card-same-match");
    expect(apart).toContain("Local 1 – Visita 1 · Casa Dos");
  });

  test("the sheet does too, and a house that sells them as one bet is named", async () => {
    const sold = [{ ...together[0]!, odds: "3.40", sold_by: "Casa Uno" }];
    const html = await draw(sheet, legs, { combined_odds: "6.97", together: sold });
    expect(html.match(/data-testid="slip-leg"/g)).toHaveLength(3);
    expect(html.match(/data-testid="slip-open-match"/g)).toHaveLength(2);
    expect(sameMatch(html, "slip-same-match")).toContain("Juntas 3,40 en Casa Uno");
    // without a price for one of them there is nothing to say of the whole
    const none = [{ ...together[0]!, odds: null, multiplied_odds: null }];
    expect(await draw(sheet, legs, { combined_odds: null, together: none })).not.toContain(
      "joint-odds",
    );
  });

  test("two that cannot go together: what to change beside them, and neither a total nor a chance, in the card and in the sheet", async () => {
    const refused = {
      ok: false,
      errors: [{ code: "contradictory_same_match", leg: 2, with: 1 }],
      combined_odds: "8.61",
    };
    const why = "Selecciones 1 y 2: no pueden darse las dos en el mismo partido.";
    const card = await draw(<SlipCard />, legs, refused);
    expect(sameMatch(card, "slip-card-same-match")).toContain(why);
    expect(card).toMatch(/<dl class="[^"]*\bhidden\b/);
    const html = await draw(sheet, legs, refused);
    expect(sameMatch(html, "slip-same-match")).toContain(why);
    expect(html.match(/data-testid="slip-error"/g)).toHaveLength(1);
    for (const out of [card, html]) expect(out).not.toContain("joint-odds");
    expect(html).not.toContain('data-testid="slip-summary"');
    expect(html).not.toContain("8,61");
  });
});

describe("«Todo junto, en las tuyas» (UX-568)", () => {
  const house = (id: number, name: string) => ({ id, provider_id: 100 + id, name, recent: true });
  const mine = {
    bookmakers: [house(1, "Bet365"), house(2, "Betano"), house(3, "Bwin")],
    exchanges: [{ key: "kalshi" as const, name: "Kalshi", kind: "prediction" as const }],
  };
  const legs = [leg(1), leg(2, "OU"), leg(3)];
  const paid = {
    houses: [
      { bookmaker_id: 1, name: "Bet365", odds: ["2.00", "1.80", "1.50"] },
      { bookmaker_id: 2, name: "Betano", odds: ["2.05", "1.85", "1.52"] },
      { bookmaker_id: 3, name: "Bwin", odds: ["2.10", null, "1.55"] },
      { bookmaker_id: 9, name: "Otra", odds: ["2.20", "1.90", "1.60"] },
    ],
    exchanges: [{ key: "kalshi" as const, name: "Kalshi", odds: ["2.00", "1.80", "1.50"] }],
  };
  /** Each one's name, what it says and what it pays, in the order they are drawn. */
  const rows = (html: string) =>
    [
      ...(html.split('data-testid="slip-at-mine"')[1] ?? "").matchAll(
        /text-sm font-semibold">([^<]*)<\/span><span[^>]*data-missing="\d+"[^>]*>([^<]*)<\/span><\/span><span class="numeric[^>]*>(?:<span[^>]*>)?([^<]*)</g,
      ),
    ].map((m) => `${m[1]} · ${m[2]} · ${m[3]}`);

  test("where it can be put together and what it pays there, the most first; and what is missing in the rest", async () => {
    const html = await draw(sheet, legs, paid, "0.5", mine);
    expect(rows(html)).toEqual([
      "Betano · Tiene las 3 · 5,76",
      "Bet365 · Tiene las 3 · 5,40",
      "Kalshi · Tiene las 3, por separado · —",
      "Bwin · Le falta la 2: Más/Menos goles · —",
    ]);
    // the total of the parlay stays the best of all, and a house that is not theirs is not named
    expect(html).not.toContain("Otra");
  });

  test("several missing by their numbers, and none at all", async () => {
    const some = { houses: [{ bookmaker_id: 1, name: "Bet365", odds: ["2.00", null, null] }], exchanges: [] }; // prettier-ignore
    const html = await draw(sheet, legs, some, "0.5", mine);
    expect(rows(html)[0]).toBe("Bet365 · Le faltan la 2 y la 3 · —");
    expect(rows(html)[1]).toBe("Betano · No tiene ninguna · —");
  });

  test("nothing for who chose none, for one selection, nor from an answer that names nobody", async () => {
    expect(await draw(sheet, legs, paid)).not.toContain("slip-at-mine");
    expect(await draw(sheet, [leg(1)], paid, "0.5", mine)).not.toContain("slip-at-mine");
    expect(await draw(sheet, legs, {}, "0.5", mine)).not.toContain("slip-at-mine");
  });
});
