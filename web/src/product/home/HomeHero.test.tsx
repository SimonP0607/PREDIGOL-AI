/// <reference types="bun" />
/**
 * «El día en PrediGol» (sheets I01, I03, I06), rendered: the three figures count only what the page already knows and leave out
 * what is zero or unknown; a day without picks says so, with the way to «Ver por qué» and to «Cómo se decide».
 */
import { describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { heroFigures, heroLine, HomeHero, type HeroFacts } from "./HomeHero";

setLocale("es");

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const FACTS: HeroFacts = {
  picks: 0,
  evaluation: false,
  parlay: false,
  matches: 11,
  live: 1,
  forecasts: 7,
};

describe("heroFigures", () => {
  test("matches, forecasts and live, in that order, with their words", () => {
    expect(heroFigures(FACTS).map((f) => [f.key, f.value, f.label])).toEqual([
      ["matches", 11, "partidos hoy"],
      ["forecasts", 7, "con pronóstico"],
      ["live", 1, "en vivo"],
    ]);
  });

  test("one match reads in the singular", () => {
    expect(heroFigures({ ...FACTS, matches: 1 })[0]?.label).toBe("partido hoy");
  });

  test("a figure that is zero or not known is left out, never shown as 0", () => {
    expect(heroFigures({ ...FACTS, live: 0, forecasts: null, matches: null })).toEqual([]);
  });

  test("without picks the line keeps only the parlay of the day: the counts are cards of their own", () => {
    expect(heroLine(FACTS)).toEqual([]);
    expect(heroLine({ ...FACTS, parlay: true })).toEqual(["1 parlay del día"]);
  });

  test("with picks the line reads the parlay, the matches and what is in play (sheet I02)", () => {
    expect(heroLine({ ...FACTS, picks: 3, parlay: true, matches: 14 })).toEqual([
      "1 parlay del día",
      "14 partidos",
      "1 en vivo",
    ]);
    expect(heroLine({ ...FACTS, picks: 3, matches: 1, live: 0 })).toEqual(["1 partido"]);
  });
});

describe("HomeHero", () => {
  test("a day without picks: the honest sentence, why and how it is decided, and the three figures", async () => {
    const markup = await html(<HomeHero facts={FACTS} />);
    expect(markup).toContain("Hoy no hay pick");
    expect(markup).toContain('data-testid="home-hero-picks"');
    expect(markup).toContain('data-testid="home-hero-how"');
    expect(markup).toContain('href="/transparency/methodology"');
    expect(markup).toContain('data-testid="home-hero-figures"');
    expect(markup).not.toContain("recomendados");
  });

  test("a day with picks: the count and the way to them, without the way to the method", async () => {
    const markup = await html(<HomeHero facts={{ ...FACTS, picks: 3, parlay: true }} />);
    expect(markup).toContain("picks recomendados");
    expect(markup).not.toContain('data-testid="home-hero-how"');
    expect(markup).toContain("1 parlay del día · 11 partidos · 1 en vivo");
    // the counts are the line, not three cards
    expect(markup).not.toContain("home-hero-figures");
    expect(markup).toContain('data-testid="home-hero-matches"');
  });

  test("a day without picks: the three figures are cards below the hero, not inside it", async () => {
    const markup = await html(<HomeHero facts={FACTS} />);
    const hero = markup.slice(markup.indexOf("<section"), markup.indexOf("</section>"));
    expect(hero).not.toContain("home-hero-figures");
    expect(markup.indexOf("home-hero-figures")).toBeGreaterThan(markup.indexOf("</section>"));
  });

  test("nothing known yet beyond the picks: no figures strip", async () => {
    const markup = await html(
      <HomeHero facts={{ ...FACTS, matches: null, live: null, forecasts: null }} />,
    );
    expect(markup).not.toContain("home-hero-figures");
  });
});
