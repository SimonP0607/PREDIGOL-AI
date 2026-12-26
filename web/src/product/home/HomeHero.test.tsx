/// <reference types="bun" />
/**
 * «El día en PrediGol» (sheets I01, I03, I06; UX-506): which of its four states a day is in - with picks, still being looked at,
 * without matches, or with none that met what a pick needs - and what each one says: one title, one sentence at most, one way on.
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
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import type { DailyBoard } from "@/lib/api/v1/types_records";
import type { NoPick } from "@/lib/api/v1/types_today";
import { heroBody, heroFacts, HomeHero, type HeroFacts } from "./HomeHero";

setLocale("es");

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
    .replace(/\s+/g, " ")
    .trim();
}

function board(over: { picks?: number; parlay?: number; evaluation?: boolean } = {}): DailyBoard {
  const legs = (n: number) => Array.from({ length: n }, () => ({}));
  return {
    evaluation_mode: over.evaluation ?? false,
    set: over.picks ? { items: legs(over.picks) } : null,
    daily_parlay: over.parlay ? { legs: legs(over.parlay) } : null,
    multiday_parlay: null,
  } as unknown as DailyBoard;
}

const day = (over: Partial<NoPick> = {}): NoPick => ({
  day: "2026-12-26",
  state: "none",
  stage: "odds",
  reason: "no_qualified_candidates",
  matches: 149,
  ...over,
});

describe("heroFacts: the state of the day", () => {
  test("nothing is said until the day's picks are known", () => {
    expect(heroFacts(undefined, day())).toBeNull();
  });

  test("picks on the board are the day, whatever /today counts", () => {
    const facts = heroFacts(board({ picks: 3, parlay: 2 }), day());
    expect(facts).toMatchObject({ state: "picks", picks: 3, parlay: true });
  });

  test("no picks: being looked at, no matches, or none that met what is asked - never one for another", () => {
    const state = (over: Partial<NoPick>) => heroFacts(board(), day(over))?.state;
    expect(state({ state: "reviewing", reason: null })).toBe("reviewing");
    expect(state({ reason: "no_matches", matches: 0 })).toBe("noMatches");
    expect(state({})).toBe("none");
  });

  test("the day has picks but the board was read before them: they are on their way, not missing", () => {
    expect(heroFacts(board(), day({ state: "picks", reason: null }))?.state).toBe("reviewing");
  });

  test("why there are none is not known: it is not told as any of the others", () => {
    expect(heroFacts(board(), null)).toMatchObject({ state: "unknown", matches: null });
    expect(heroFacts(board(), undefined)?.state).toBe("unknown");
    // with picks on the board nothing is missing
    expect(heroFacts(board({ picks: 1 }), undefined)?.state).toBe("picks");
  });

  test("the owner's preview of an empty evaluation is an empty day, never «being looked at»", () => {
    const facts = heroFacts(board({ evaluation: true }), day({ state: "reviewing" }));
    expect(facts).toMatchObject({ state: "none", evaluation: true });
  });
});

const FACTS: HeroFacts = {
  state: "none",
  picks: 0,
  evaluation: false,
  parlay: false,
  matches: 149,
};

describe("heroBody: one sentence at most", () => {
  test("a day with picks only adds its parlay", () => {
    expect(heroBody({ ...FACTS, state: "picks", picks: 3 })).toBeNull();
    expect(heroBody({ ...FACTS, state: "picks", picks: 3, parlay: true })).toBe("1 parlay del día");
  });

  test("an empty day says how many matches there were - one or many -, and nothing when that is not known", () => {
    expect(heroBody(FACTS)).toBe(
      "De los 149 partidos de hoy, ninguno cumple todo lo que pedimos para recomendarlo.",
    );
    expect(heroBody({ ...FACTS, matches: 1 })).toBe(
      "El único partido de hoy no cumple todo lo que pedimos para recomendarlo.",
    );
    expect(heroBody({ ...FACTS, matches: null })).toBeNull();
    expect(heroBody({ ...FACTS, state: "unknown", matches: null })).toBe(
      "No pudimos cargar el motivo.",
    );
  });
});

describe("HomeHero", () => {
  const links = (markup: string) => [...markup.matchAll(/href="([^"]+)"/g)].map((x) => x[1]);

  test("with picks: the count, «Ver los picks» and nothing about why", async () => {
    const markup = await html(
      <HomeHero facts={{ ...FACTS, state: "picks", picks: 3, parlay: true }} />,
    );
    expect(text(markup)).toContain("3 picks recomendados 1 parlay del día Ver los picks");
    expect(markup).toContain('data-picks="3"');
    expect(links(markup)).toEqual(["/picks"]);
  });

  test("one pick reads in the singular", async () => {
    const page = text(await html(<HomeHero facts={{ ...FACTS, state: "picks", picks: 1 }} />));
    expect(page).toContain("1 pick recomendado");
    expect(page).not.toContain("recomendados");
  });

  test("without picks: said once, with its sentence and «Ver por qué», where Picks tells it whole", async () => {
    const markup = await html(<HomeHero facts={FACTS} />);
    const page = text(markup);
    expect(page.match(/Hoy no hay picks/g)).toHaveLength(1);
    expect(page).toContain("De los 149 partidos de hoy");
    expect(page).toContain("Ver por qué");
    expect(links(markup)).toEqual(["/picks"]);
    expect(page).not.toContain("recomendado ");
  });

  test("still being looked at: nothing is missing yet, and the way is to the matches", async () => {
    const markup = await html(<HomeHero facts={{ ...FACTS, state: "reviewing" }} />);
    const page = text(markup);
    expect(page).toContain("Estamos revisando los partidos de hoy");
    expect(page).toContain("Los picks salen cuando terminemos.");
    expect(page).not.toContain("no hay");
    expect(links(markup)).toEqual(["/matches"]);
  });

  test("a day without matches says that, not that none was good enough", async () => {
    const markup = await html(<HomeHero facts={{ ...FACTS, state: "noMatches", matches: null }} />);
    const page = text(markup);
    expect(page).toContain("Hoy no hay partidos");
    expect(page).toContain("No juega ninguna de las ligas que seguimos.");
    expect(page).not.toContain("recomendar");
    expect(links(markup)).toEqual(["/matches"]);
  });

  test("the owner's preview says evaluation and never «recomendado»", async () => {
    const page = text(
      await html(<HomeHero facts={{ ...FACTS, state: "picks", picks: 2, evaluation: true }} />),
    );
    expect(page).toContain("2 picks en evaluación");
    expect(page).not.toContain("recomendad");
  });

  test("in «Solo fútbol» or on a pause it is out of the page: it counts picks", async () => {
    const value = { user: { role: "USER", wellbeing: { active: true } } };
    const markup = await html(
      <AuthContextForTests.Provider value={value as never}>
        <HomeHero facts={{ ...FACTS, state: "picks", picks: 3 }} />
      </AuthContextForTests.Provider>,
    );
    expect(markup).toBe("");
  });
});
