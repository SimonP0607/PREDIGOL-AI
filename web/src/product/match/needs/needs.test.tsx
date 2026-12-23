/** UX-409: what each side needs of the other matches, from the combinations the server counts (IA-525). */
import { afterEach, beforeAll, describe, expect, it } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterContextProvider,
} from "@tanstack/react-router";
import type {
  CombinationResult,
  CombinationRival,
  CombinationSide,
  MatchCombinations,
} from "@/lib/api/v1/types_reading";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { NeedsBlock, NeedsLead } from "./Needs";
import { benfica, gharafa, millonarios, qatar } from "./needsFixtures";
import { endsOn, opensOn, said, sidesOf, standingOf, takes, titleOf } from "./needsModel";
import { NEEDS_CATALOG } from "./needsText";

/** The markup inside a router: the rivals' matches are links. */
function inRouter(node: ReactNode): string {
  const root = createRootRoute({ component: () => node });
  const router = createRouter({ routeTree: root, history: createMemoryHistory() });
  return renderToStaticMarkup(
    <RouterContextProvider router={router}>{node}</RouterContextProvider>,
  );
}

beforeAll(() => setTimeZone("America/Bogota"));
afterEach(() => setLocale("es"));

const results = (side: CombinationSide | null | undefined) => side?.objectives[0]?.results ?? [];
const words = (r: CombinationResult | undefined) => (r ? said(r).join(" ") : "");

/** A result that depends on `n` rivals, with what the server counted of them. */
function others(
  n: number,
  over: Partial<CombinationResult>,
  rival: Partial<CombinationRival> = {},
): CombinationResult {
  const rivals = Array.from({ length: n }, (_, i): CombinationRival => {
    const team = { id: i + 1, name: `Rival ${i + 1}`, provider_team_id: i + 1, logo_url: null };
    return {
      team,
      points: 9,
      left: 1,
      match: null,
      if_wins: "above",
      if_draws: "level",
      if_loses: "behind",
      level_with: 1,
      above_with: 3,
      ...rival,
    };
  });
  return {
    result: "win",
    state: "others",
    points: 10,
    behind: 1,
    not_above: 1,
    certain: true,
    rivals,
    ...over,
  };
}

describe("what a result needs of the others", () => {
  it("says how many rivals have to end behind, how many above lose it, and who decides the rest", () => {
    expect(results(gharafa.home).map((r) => words(r))).toEqual([
      "Al menos 5 de estos 6 tienen que terminar por detrás. Si 2 o más lo pasan, no lo consigue. En los demás casos, deciden los desempates.",
      "Pase lo que pase en los demás partidos.",
      "Pase lo que pase en los demás partidos.",
    ]);
    expect(words(results(benfica.home)[0])).toBe(
      "Al menos 8 de estos 13 tienen que terminar por detrás. Si 6 o más lo pasan, no lo consigue. En los demás casos, deciden los desempates.",
    );
  });

  it("leaves out what cannot happen: that so many end above", () => {
    // Real Madrid with a draw: 6 above would leave it out, and only two of the ten can end above
    const draw = results(benfica.away)[1]!;
    expect(draw.rivals.filter((r) => r.above_with !== null)).toHaveLength(2);
    expect(words(draw)).toBe(
      "Al menos 5 de estos 10 tienen que terminar por detrás. Si no, deciden los desempates.",
    );
    expect(words(results(qatar.home)[0])).toBe(
      "Al menos uno de estos 7 tiene que terminar por detrás. Si no, deciden los desempates.",
    );
  });

  it("names the rival when there is only one", () => {
    expect(words(results(millonarios.home)[0])).toBe(
      "Bucaramanga tiene que terminar por detrás. Si no, deciden los desempates.",
    );
    expect(words(others(1, {}))).toBe(
      "Rival 1 tiene que terminar por detrás. Si Rival 1 lo pasa, no lo consigue. En los demás casos, deciden los desempates.",
    );
  });

  it("without a sure way, says that at best it ends level", () => {
    expect(words(results(millonarios.home)[1])).toBe(
      "Como mucho iguala a puntos: deciden los desempates. Si uno lo pasa, no lo consigue.",
    );
    expect(words(others(3, { certain: false, behind: null, not_above: 0 }))).toBe(
      "Como mucho iguala a puntos: deciden los desempates.",
    );
  });

  it("when nobody can end level, not enough behind is the place lost", () => {
    const never = { level_with: null, if_draws: "above" } as const;
    expect(words(others(3, { behind: 2, not_above: 2 }, never))).toBe(
      "Al menos 2 de estos 3 tienen que terminar por detrás. Si no, no lo consigue.",
    );
    expect(words(others(3, { behind: 3, not_above: 3 }, never))).toBe(
      "Los 3 tienen que terminar por detrás. Si no, no lo consigue.",
    );
  });

  it("level with clubs that have finished, and a count the server could not make", () => {
    expect(words(others(0, { state: "level" }))).toBe(
      "Termina igualado a puntos: deciden los desempates.",
    );
    expect(words(others(0, {}))).toBe("Depende de otros resultados.");
  });

  /** The contract's rule, read back from the words: every way the rivals can end gives what the text says. */
  it("the words and the contract agree in every count", () => {
    for (let n = 1; n <= 6; n++)
      for (let behind = 1; behind <= n; behind++)
        for (let notAbove = 0; notAbove <= behind; notAbove++) {
          const text = words(others(n, { behind, not_above: notAbove }));
          const out = n - notAbove + 1; // so many above lose it
          expect(text.includes("no lo consigue")).toBe(out <= n);
          if (n > 1 && out > 1 && out < n) expect(text).toContain(`Si ${out} o más lo pasan`);
          if (n > 1 && behind > 1 && behind < n) expect(text).toContain(`Al menos ${behind} de`);
          expect(text).toContain("deciden los desempates");
        }
  });

  it("a rival with more than one match left says the points it takes", () => {
    const two = { left: 2, if_wins: null, if_draws: null, if_loses: null } as const;
    const first = (r: Partial<CombinationRival>) => takes(others(1, {}, r).rivals[0]!);
    expect(first({ ...two, level_with: 3, above_with: 4 })).toBe(
      "Iguala si suma 3 y lo pasa si suma 4 o más, en sus 2 partidos.",
    );
    expect(first({ ...two, level_with: null, above_with: 4 })).toBe(
      "Lo pasa si suma 4 o más, en sus 2 partidos.",
    );
    expect(first({ ...two, level_with: 6, above_with: null })).toBe(
      "Iguala si suma 6, en sus 2 partidos.",
    );
  });
});

describe("the side", () => {
  it("does not write as its own a place the table has not decided", () => {
    expect(standingOf(gharafa.home!)).toBe("12.º · 3 puntos");
    expect(standingOf(millonarios.home!)).toBe("8 puntos");
    expect(standingOf({ ...gharafa.home!, points: 1 })).toBe("12.º · 1 punto");
    setLocale("en");
    expect(standingOf({ ...gharafa.home!, place: 22 })).toBe("22nd · 3 points");
  });

  it("names the one side in the title, and opens on the result that depends on others", () => {
    expect(titleOf(sidesOf(gharafa))).toBe("Qué necesita Al-Gharafa");
    expect(titleOf(sidesOf(benfica))).toBe("Qué necesita cada equipo");
    expect(opensOn(results(benfica.home))).toBe("win");
    expect(opensOn(results(benfica.away))).toBe("draw");
    expect(sidesOf(null)).toEqual([]);
  });
});

describe("the block", () => {
  const whole = (needs: MatchCombinations) => inRouter(<NeedsBlock needs={needs} />);

  it("lists the rivals of the open result: whom each plays, when, and where it ends", () => {
    const html = whole(gharafa);
    expect(html).toContain("Clasificarse para los cuartos de final");
    expect(html).toContain("Si gana, termina con 6 puntos.");
    expect(html.match(/data-testid="needs-rival"/g)).toHaveLength(6);
    expect(html).toContain("Ante Al-Sailiya");
    expect(html).toContain('href="/matches/7084575"');
    expect(html).toContain("6 puntos · 27 dic 10:30");
    // Muaither SC: above with a win and with a draw, level with a defeat
    const row = html.slice(html.indexOf("Muaither SC"), html.indexOf("Al-Rayyan SC"));
    expect([...row.matchAll(/data-standing="(\w+)"/g)].map((m) => m[1])).toEqual([
      "above",
      "above",
      "level",
    ]);
  });

  it("folds a long list and says up to when it counts, and that it is not a forecast", () => {
    const html = whole(benfica);
    expect(html).toContain("Ver los 13 rivales");
    expect(html).toContain("Cuentas de puntos con los demás partidos, no un pronóstico.");
    expect(html).toContain("Con los resultados hasta el 28 ene 04:00.");
    expect(html).toContain("Coeficiente del club");
  });

  it("never says a probability nor the place it would end in", () => {
    const all = [gharafa, qatar, benfica, millonarios].flatMap((needs) =>
      sidesOf(needs).flatMap((side) => results(side).flatMap((r) => [...said(r), endsOn(r) ?? ""])),
    );
    expect(all.join(" ")).not.toMatch(/%|combinaci|probab|\.º/i);
    expect(JSON.stringify(NEEDS_CATALOG)).not.toMatch(/%|combinaci|combinati|probab/i);
  });

  it("the short one says what each result gives, without the rivals", () => {
    const html = renderToStaticMarkup(<NeedsLead needs={benfica} onMore={() => 0} />);
    expect(html.match(/Depende de otros/g)).toHaveLength(3);
    expect(html.match(/No lo consigue/g)).toHaveLength(2);
    expect(html.match(/Lo consigue/g)).toHaveLength(1);
    expect(html).toContain("Ver las cuentas");
    expect(html).not.toContain("Marseille");
  });

  it("in English", () => {
    setLocale("en");
    const html = whole(gharafa);
    expect(html).toContain("What Al-Gharafa needs");
    expect(html).toContain("Go through to the quarter-finals");
    expect(html).toContain("At least 5 of these 6 have to end behind.");
    expect(html).toContain("The organiser decides.");
  });
});
