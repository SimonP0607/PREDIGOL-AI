/// <reference types="bun" />
/**
 * UX-333 (plan PM, PM-09-06; BE-124; lámina I07 «Tablas»): the expected table draws only a league the API marks `visible`, in the
 * API's order, with a difference outside the margin in bold, and always the label of whose xG it is, the note and the formula.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { ExpectedRow, ExpectedTableOut } from "@/lib/api/v1/types_expected";
import { ExpectedTableView } from "./ExpectedTableBlock";
import {
  expectedToShow,
  standOut,
  oneDecimal,
  outsideMargin,
  signedDecimal,
} from "./expectedModel";

afterAll(() => setLocale("es"));

const NOTE =
  "Es lo que dice el xG de los partidos ya jugados, no un pronóstico ni una señal de valor.";
const FORMULA = "Puntos esperados de un partido = 3 · P(ganar) + P(empatar).";

function row(id: number, name: string, xpts: number, margin: number, points: number): ExpectedRow {
  return {
    team: { id, name },
    matches: 17,
    xpts,
    margin95: margin,
    points,
    points_minus_xpts: points - xpts,
    xg_for: 30.6,
    xg_against: 13.5,
    xgd: 17.1,
    goals_for: 35,
    goals_against: 12,
  };
}

function table(over: Partial<ExpectedTableOut> = {}): ExpectedTableOut {
  return {
    version: "expected-table-v1",
    label: "xG de cada partido",
    formula: FORMULA,
    note: NOTE,
    competition_id: 39,
    competition_season_id: 1,
    name: "Liga Andina",
    season: 2026,
    as_of: "2026-12-18T15:00:00Z",
    xg_level: "A",
    visibility: "visible",
    matches: 169,
    without_xg: 1,
    rows: [
      row(1, "Unión Caribe", 37.8, 8.8, 44),
      row(2, "Los Nevados", 34.8, 9.6, 24),
      row(3, "Ciudad Jardín", 28.3, 10.5, 40),
    ],
    ...over,
  };
}

const ok = (d: ExpectedTableOut): Envelope<ExpectedTableOut> =>
  ({ status: "ok", data: d, reason: null, meta: {} }) as never;

describe("UX-333: what may be drawn", () => {
  test("only an answer ok, visible, with rows and their numbers", () => {
    expect(expectedToShow(undefined)).toBeNull();
    expect(
      expectedToShow({ ...ok(table()), status: "not_available", reason: "sin_cobertura" }),
    ).toBeNull();
    expect(expectedToShow(ok(table({ visibility: "no_es_liga", rows: [] })))).toBeNull();
    expect(expectedToShow(ok(table({ rows: [] })))).toBeNull();
    expect(
      expectedToShow(ok(table({ rows: [{ ...row(1, "A", 1, 1, 1), xpts: Number.NaN }] }))),
    ).toBeNull();
    expect(expectedToShow(ok(table()))?.rows).toHaveLength(3);
  });

  test("outside the margin, and the numbers in the reader's language", () => {
    setLocale("es");
    expect(outsideMargin(row(1, "A", 37.8, 8.8, 44))).toBe(false);
    expect(outsideMargin(row(2, "B", 34.8, 9.6, 24))).toBe(true);
    expect(outsideMargin(row(3, "C", 28.3, 10.5, 40))).toBe(true);
    expect(oneDecimal(37.8)).toBe("37,8");
    expect(signedDecimal(6.2)).toBe("+6,2");
    expect(signedDecimal(-10.8)).toBe("\u221210,8");
    expect(signedDecimal(0.02)).toBe("0,0");
  });
});

describe("UX-333, UX-511: the table in words", () => {
  const draw = (over: Partial<ExpectedTableOut> = {}, initialOpen = false) =>
    renderToStaticMarkup(<ExpectedTableView data={table(over)} initialOpen={initialOpen} />);

  test("who has more points and who has fewer than its chances give, only outside the margin", () => {
    setLocale("es");
    const { above, below } = standOut(table().rows);
    expect(above.map((r) => r.team.name)).toEqual(["Ciudad Jardín"]);
    expect(below.map((r) => r.team.name)).toEqual(["Los Nevados"]);
    const out = draw();
    expect(out).toContain("Con más puntos de lo normal");
    expect(out).toContain("+11,7");
    expect(out).toContain("Con menos puntos de lo normal");
    expect(out).toContain("\u221210,8");
    expect(out).toContain("No es un pronóstico");
    // inside its margin chance alone explains the difference: it is not named
    expect(out).not.toContain("Unión Caribe");
    expect(out).toContain('aria-expanded="false"');
    expect(out).not.toContain("<table");
    for (const jargon of ["xPts", "xG", "95"]) expect(out).not.toContain(jargon);
  });

  test("a club with points taken away: what it won, and why its table says fewer (UX-574)", () => {
    const say = () =>
      renderToStaticMarkup(<ExpectedTableView data={table()} docked={new Map([[3, 4]])} />);
    setLocale("es");
    expect(say()).toContain(
      "Ganó 40 puntos en la cancha y le descontaron 4; lo normal serían 28,3.",
    );
    expect(say()).toContain("Tiene 24 puntos; lo normal serían 34,8.");
    setLocale("en");
    expect(say()).toContain("40 points won on the pitch and 4 deducted; 28.3 would be normal.");
    setLocale("es");
  });

  test("nobody outside: it says so, and names nobody", () => {
    setLocale("es");
    const out = draw({ rows: [row(1, "Unión Caribe", 37.8, 8.8, 44)] });
    expect(out).toContain("Ningún equipo se sale de lo normal");
    expect(out).not.toContain("Con más puntos de lo normal");
  });

  test("the whole table: rows in the API's order, a difference outside the margin in bold, the note and the formula", () => {
    setLocale("es");
    const out = draw({}, true);
    for (const h of ["Pts", "Normal", "Dif.", "GE", "GEC", "PJ", "Equipo"])
      expect(out).toContain(h);
    const whole = out.slice(out.indexOf("<table"));
    expect(whole.indexOf("Unión Caribe")).toBeLessThan(whole.indexOf("Los Nevados"));
    expect(whole.indexOf("Los Nevados")).toBeLessThan(whole.indexOf("Ciudad Jardín"));
    expect(whole).toContain("37,8");
    expect(whole).toContain("+6,2");
    expect(whole.match(/data-outside="true"/g)).toHaveLength(2);
    expect(whole).toContain("fuera de lo que explica la suerte");
    expect(whole).toContain("Con 169 partidos; 1 queda fuera porque no se midieron sus ocasiones.");
    expect(whole).toContain(NOTE);
    expect(whole).toContain("Cómo se calcula");
    expect(whole).toContain(FORMULA);
    expect(whole).toContain("sticky left-0");
  });

  test("no line for matches without xG when there are none", () => {
    setLocale("es");
    const out = draw({ without_xg: 0 }, true);
    expect(out).toContain("Con 169 partidos");
    expect(out).not.toContain("queda fuera porque");
  });

  test("in English", () => {
    setLocale("en");
    const out = draw({}, true);
    expect(out).toContain("With more points than normal");
    expect(out).toContain("With 169 matches; 1 is left out because its chances were not measured.");
    // the note the API writes in Spanish (UX-426)
    expect(out).toContain("neither a forecast nor a sign of value.");
    expect(out).not.toContain(NOTE);
    expect(out).toContain("How it is worked out");
    setLocale("es");
  });
});
