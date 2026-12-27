/// <reference types="bun" />
/**
 * UX-332, UX-511 (plan PM, PM-08-05; BE-123; lámina I05): how strong a team's coming rivals are. In a sentence under its calendar, said
 * only when the interval says so; one tap away, only an index the API computed, read against its league's mean (never with labels the
 * contract does not have), with what makes it uncertain and always with the contract's note and formula.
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
import { setLocale } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { DifficultyRival, ScheduleDifficultyOut } from "@/lib/api/v1/types_difficulty";
import { DifficultyFigures, DifficultyLine } from "./DifficultyBlock";
import { difficultyAxis, difficultyToShow, eloNumber, gapNumber } from "./scheduleDifficulty";

afterAll(() => setLocale("es"));

const NOTE = "Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados.";
const FORMULA =
  "Dificultad = media de la fuerza Elo de los próximos rivales, tal como se les enfrenta.";

function rival(
  id: number,
  name: string,
  venue: DifficultyRival["venue"],
  elo: number | null,
  extra: Partial<DifficultyRival> = {},
): DifficultyRival {
  const faced = elo === null ? null : elo + (venue === "away" ? 65 : venue === "home" ? -65 : 0);
  return {
    fixture_id: id,
    kickoff_at: "2026-12-20T20:00:00Z",
    opponent: { id: id * 10, name, provider_team_id: id * 100, logo_url: null },
    venue,
    elo,
    elo_faced: faced,
    rated_matches: 47,
    flag: null,
    ...extra,
  };
}

function data(over: Partial<ScheduleDifficultyOut> = {}): ScheduleDifficultyOut {
  return {
    version: "schedule-difficulty-v1",
    team_id: 1,
    as_of: "2026-12-18T15:00:00Z",
    elo_run: { version: "elo-v1", run_id: 9 },
    rivals: [
      rival(1, "Unión Caribe", "away", 1648),
      rival(2, "Sporting Sabana", "home", 1489),
      rival(3, "Bahía Azul", "away", 1602),
      rival(4, "Los Nevados", "home", 1571),
      rival(5, "Lagunas FC", "away", 1433),
    ],
    difficulty: {
      n: 5,
      index: 1561.6,
      margin95: 18.2,
      interval95: [1543.4, 1579.8],
      home: { n: 2, index: 1465 },
      away: { n: 3, index: 1626 },
      unrated: 0,
      state: "medido",
    },
    league: {
      competition: { id: 7, name: "Liga Andina" },
      season: 2026,
      rated_teams: 20,
      mean: 1512,
      gap: 49.6,
    },
    formula: FORMULA,
    note: NOTE,
    ...over,
  };
}

const ok = (d: ScheduleDifficultyOut): Envelope<ScheduleDifficultyOut> =>
  ({ status: "ok", data: d, reason: null, meta: {} }) as never;

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/teams/1"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

describe("UX-332: what may be drawn", () => {
  test("only an answer ok with an index computed from a rated rival", () => {
    expect(difficultyToShow(undefined)).toBeNull();
    expect(
      difficultyToShow({ ...ok(data()), status: "not_available", reason: "sin_partidos" }),
    ).toBeNull();
    const none = data();
    none.difficulty = { ...none.difficulty, index: null, n: 0, state: "sin_partidos" };
    expect(difficultyToShow(ok(none))).toBeNull();
    const v = difficultyToShow(ok(data()));
    expect(v?.index).toBe(1561.6);
    expect(v?.low).toBe(1543.4);
    expect(v?.high).toBe(1579.8);
    // the league's mean below the interval: rivals rated above the average
    expect(v?.side).toBe("below");
    expect(v?.sentence).toBe("above");
    expect(v?.few).toEqual([]);
  });

  test("against the league: above, below, inside, or only the gap without an interval", () => {
    const below = data({ league: { ...data().league!, mean: 1620, gap: -58.4 } });
    expect(difficultyToShow(ok(below))?.sentence).toBe("below");
    const inside = data({ league: { ...data().league!, mean: 1560, gap: 1.6 } });
    expect(difficultyToShow(ok(inside))?.sentence).toBe("inside");
    const noInterval = data();
    noInterval.difficulty = { ...noInterval.difficulty, margin95: null, interval95: null };
    const v = difficultyToShow(ok(noInterval));
    expect(v?.low).toBeNull();
    expect(v?.sentence).toBe("gapOnly");
    expect(difficultyToShow(ok(data({ league: null })))?.sentence).toBeNull();
  });

  test("an axis on round numbers, wider than everything drawn", () => {
    expect(difficultyAxis([1424, 1713, 1512, 1561.6])).toEqual([1350, 1750]);
    const [a0, a1] = difficultyToShow(ok(data()))!.axis;
    expect(a0).toBeLessThan(1424);
    expect(a1).toBeGreaterThan(1713);
  });

  test("Elo in whole points; a gap with its sign", () => {
    setLocale("es");
    expect(eloNumber(1561.6)).toBe("1562");
    expect(gapNumber(49.6)).toBe("+50");
    expect(gapNumber(-40.2)).toBe("\u221240");
    expect(gapNumber(0.3)).toBe("0");
  });
});

describe("UX-511: the sentence under the calendar", () => {
  const line = (over: Partial<ScheduleDifficultyOut> = {}) =>
    html(<DifficultyLine v={difficultyToShow(ok(data(over)))!} />);

  test("against the mean of its league, in words and without a figure; the figures are folded", async () => {
    setLocale("es");
    const out = await line();
    expect(out).toContain("Le vienen rivales más fuertes de lo normal en su liga.");
    expect(out).toContain("Qué tan fuertes son sus 5 próximos rivales");
    expect(out).toContain("<details");
    expect(out).not.toContain("<details open");
    expect(out.slice(0, out.indexOf("<details"))).not.toMatch(/\d{4}|Elo|Intervalo/);
    const below = await line({ league: { ...data().league!, mean: 1620, gap: -58.4 } });
    expect(below).toContain("Le vienen rivales más flojos de lo normal en su liga.");
    const inside = await line({ league: { ...data().league!, mean: 1560, gap: 1.6 } });
    expect(inside).toContain("Le vienen rivales de un nivel normal en su liga.");
  });

  test("without an interval nobody can say so: only the way to the figures", async () => {
    setLocale("es");
    const d = data();
    d.difficulty = { ...d.difficulty, margin95: null, interval95: null, state: "incierto" };
    const out = await html(<DifficultyLine v={difficultyToShow(ok(d))!} />);
    expect(out).not.toContain('data-testid="difficulty-words"');
    expect(out).toContain("Qué tan fuertes son sus 5 próximos rivales");
  });

  test("in English", async () => {
    setLocale("en");
    const out = await line();
    expect(out).toContain("Its next opponents are stronger than usual in its league.");
    expect(out).toContain("How strong its next 5 opponents are");
    setLocale("es");
  });
});

describe("UX-332: the figures", () => {
  test("the index with its margin, the league, each side, each rival, the note and the formula", async () => {
    setLocale("es");
    const out = await html(<DifficultyFigures v={difficultyToShow(ok(data()))!} />);
    expect(out).toContain("1562");
    expect(out).toContain("± 18");
    expect(out).toContain("Fuerza media de los rivales, tal como se les enfrenta");
    expect(out).toContain("Rivales valorados por encima de la media de su liga: +50 puntos.");
    expect(out).toContain(
      "Intervalo del 95\u00a0%: 1543 a 1580 · la media de la Liga Andina (1512) queda por debajo",
    );
    expect(out).toContain("Como local");
    expect(out).toContain("1465");
    expect(out).toContain("Como visitante");
    expect(out).toContain("1626");
    expect(out).toContain("Valoración 1648 · +65 fuera");
    expect(out).toContain("1713");
    expect(out).toContain("Valoración 1489 · −65 en casa");
    expect(out).toContain("1424");
    expect(out).toContain(NOTE);
    expect(out).toContain("Cómo se calcula");
    expect(out).toContain(FORMULA);
    expect(out).not.toContain("Incierto");
    expect(out).not.toContain('data-testid="difficulty-warnings"');
    // labels the contract does not have are never drawn; gold is PrediGol's recommendation only
    expect(out).not.toMatch(/>(Muy alta|Alta|Media|Baja)</);
    expect(out).not.toContain("gold");
    // drawn at a phone's width until its box is measured
    expect(out).toContain('viewBox="0 0 326 48"');
  });

  test("uncertain: says which rival is rated on few matches, and one without a rating", async () => {
    setLocale("es");
    const d = data();
    d.rivals[4] = rival(5, "Lagunas FC", "away", 1433, {
      rated_matches: 6,
      flag: "pocas_partidas",
    });
    d.rivals.push(rival(6, "Puerto Viejo", "home", null, { rated_matches: 0 }));
    d.difficulty = {
      ...d.difficulty,
      unrated: 1,
      state: "incierto",
      margin95: 24,
      interval95: [1537.6, 1585.6],
    };
    const out = await html(<DifficultyFigures v={difficultyToShow(ok(d))!} />);
    expect(out).toContain("Incierto");
    expect(out).toContain(
      "Lagunas FC tiene pocos partidos valorados: su valoración aún está cerca del valor de partida.",
    );
    expect(out).toContain("1 rival sin valoración no cuenta en la media.");
    expect(out).toContain("Pocos partidos valorados");
    expect(out).toContain("Sin valoración");
    expect(out).toContain("No cuenta en la media");
  });

  test("without an interval: no band, and it says why", async () => {
    setLocale("es");
    const d = data();
    d.difficulty = { ...d.difficulty, margin95: null, interval95: null, state: "incierto" };
    const out = await html(<DifficultyFigures v={difficultyToShow(ok(d))!} />);
    expect(out).toContain("Sin intervalo: falta cuánto se movió la valoración de algún rival.");
    expect(out).toContain("+50 puntos frente a la media de su liga.");
    expect(out).not.toContain("± ");
    expect(out).not.toContain("Intervalo del 95 %:");
    expect(out).not.toContain("<rect");
  });

  test("in English", async () => {
    setLocale("en");
    const out = await html(<DifficultyFigures v={difficultyToShow(ok(data()))!} />);
    expect(out).toContain("Mean strength of the rivals, as the team faces them");
    expect(out).toContain("Rivals rated above their league&#x27;s average: +50 points.");
    expect(out).toContain("Rating 1,648 · +65 away");
    // the note the API writes in Spanish (UX-426)
    expect(out).toContain("It is how strong the rivals are rated, not a forecast of results.");
    expect(out).not.toContain(NOTE);
    expect(out).toContain("How it is computed");
    setLocale("es");
  });
});
