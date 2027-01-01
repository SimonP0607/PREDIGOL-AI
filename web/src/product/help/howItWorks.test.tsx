/// <reference types="bun" />
/**
 * «Cómo funciona PrediGol» (plan de cierre UX, 1.6; UX-516), without a browser: a card for each part of the menu and three for what
 * its numbers mean, each with its four texts in Spanish and English; every card leads to a page that exists and to a glossary
 * term that exists; the kinds of bet and how a pick ends are the glossary's own definitions; a card named in the address arrives
 * open; and the page says that its examples are invented.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale, translate } from "@/lib/i18n";
import { isTerm, termName, termShort } from "@/lib/glossary";
import { HowItWorksPage } from "./HowItWorksPage";
import {
  HOW_CARDS,
  HOW_CARD_IDS,
  HOW_NUMBERS,
  HOW_PARTS,
  HOW_PATH,
  cardAnchor,
} from "./howItWorks";

afterAll(() => setLocale("es"));

async function html(node: ReactNode, at: string = HOW_PATH): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: [at] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const PAGES = [
  /^\/home$/,
  /^\/matches$/,
  /^\/news$/,
  /^\/picks$/,
  /^\/parlays$/,
  /^\/odds$/,
  /^\/my-picks$/,
  /^\/profile$/,
  /^\/teams$/,
  /^\/streaks$/,
];

describe("the cards", () => {
  test("the parts as the menu orders them, then what the numbers mean, none repeated", () => {
    expect([...HOW_PARTS]).toEqual([
      "home",
      "matches",
      "analysis",
      "news",
      "picks",
      "parlays",
      "odds",
      "myPicks",
      "stats",
      "streaks",
      "favorites",
    ]);
    expect([...HOW_NUMBERS]).toEqual(["probabilities", "markets", "states"]);
    expect(HOW_CARDS.map((c) => c.id)).toEqual([...HOW_CARD_IDS]);
    expect(new Set(HOW_CARDS.map((c) => cardAnchor(c.id))).size).toBe(14);
  });

  test("each card has its title and its three texts in both languages, none empty", () => {
    const gaps: string[] = [];
    for (const locale of ["es", "en"] as const) {
      for (const card of HOW_CARDS) {
        const ids = ["title", "what", "read", "example"].map(
          (part) => `helpbook.howItWorks.cards.${card.id}.${part}`,
        );
        for (const id of [...ids, `helpbook.howItWorks.go.${card.id}`]) {
          const text = translate(id, undefined, locale);
          if (text === id || text.trim() === "") gaps.push(`${locale} ${id}`);
        }
      }
    }
    expect(gaps).toEqual([]);
  });

  test("each card leads to a page of the app and to a term of the glossary that exists", () => {
    for (const card of HOW_CARDS) {
      expect([card.id, PAGES.some((p) => p.test(card.to))]).toEqual([card.id, true]);
      expect([card.id, isTerm(card.term)]).toEqual([card.id, true]);
      for (const shown of card.shows ?? []) expect([shown, isTerm(shown)]).toEqual([shown, true]);
    }
  });

  test("the markets of the plan and the states of a pick are shown with the glossary's definitions", () => {
    const markets = HOW_CARDS.find((c) => c.id === "markets")?.shows ?? [];
    expect(markets.map((k) => termName(k))).toEqual([
      "Resultado final (1X2)",
      "Más/Menos goles",
      "Ambos marcan",
      "Hándicap asiático",
      "Doble oportunidad",
    ]);
    const states = HOW_CARDS.find((c) => c.id === "states")?.shows ?? [];
    expect(states.map((k) => termName(k))).toEqual([
      "Pendiente",
      "En juego",
      "Ganado",
      "Perdido",
      "Devuelto",
      "Medio ganado",
      "Medio perdido",
      "Anulado",
    ]);
    for (const k of [...markets, ...states]) expect(termShort(k).length).toBeGreaterThan(10);
  });
});

describe("the page", () => {
  test("every card folded with its anchor and what it is in sight, its link and the note that the examples are invented", async () => {
    const page = await html(<HowItWorksPage />);
    for (const card of HOW_CARDS) expect(page).toContain(`id="${cardAnchor(card.id)}"`);
    expect((page.match(/data-testid="how-card"/g) ?? []).length).toBe(14);
    expect((page.match(/data-testid="how-go"/g) ?? []).length).toBe(14);
    expect(page).not.toMatch(/<details [^>]*open=""/);
    expect(page).toContain("Ir a Mis picks");
    expect(page).toContain("son inventados");
    expect(page).toContain("No es una casa de apuestas");
  });

  test("the card an address names arrives open, and only that one", async () => {
    const page = await html(<HowItWorksPage />, `${HOW_PATH}#card-picks`);
    const open = [...page.matchAll(/<details ([^>]*)>/g)].filter((m) => m[1]?.includes('open=""'));
    expect(open).toHaveLength(1);
    expect(open[0]?.[1]).toContain('id="card-picks"');
  });

  test("in English too", async () => {
    setLocale("en");
    const page = await html(<HowItWorksPage />);
    setLocale("es");
    expect(page).toContain("How PrediGol works");
    expect(page).toContain("Go to My picks");
    expect(page).toContain("are made up");
  });

  test("a reader is never promised a result", async () => {
    const page = await html(<HowItWorksPage />);
    expect(page).toContain("ningún pronóstico garantiza un resultado");
    expect(page).not.toMatch(/ganancia segura|sin riesgo|siempre gana/i);
  });
});

describe("the welcome tour's words", () => {
  test("the way to it gives no number, and its card the one there is on the screen (UX-636)", () => {
    expect(translate("onboarding.welcome.about.tour")).toBe("Ver un recorrido corto");
    expect(translate("guides.general.welcome.start", { n: 4 })).toBe("Empezar (4 pasos)");
  });
});
