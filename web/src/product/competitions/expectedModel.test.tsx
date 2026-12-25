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
import { expectedToShow, oneDecimal, outsideMargin, signedDecimal } from "./expectedModel";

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

describe("UX-333: the table", () => {
  test("label, rows in the API's order, a difference outside the margin in bold, the note and the formula", () => {
    setLocale("es");
    const out = renderToStaticMarkup(<ExpectedTableView data={table()} />);
    expect(out).toContain("xG de cada partido");
    expect(out).toContain(
      "Los puntos que daría el xG de los partidos ya jugados, junto a los que sumó cada equipo, de más a menos xPts.",
    );
    for (const h of ["xPts", "Pts", "Dif.", "xG", "xGC", "PJ", "Equipo"]) expect(out).toContain(h);
    expect(out).toContain("Puntos esperados con el xG de cada partido");
    expect(out.indexOf("Unión Caribe")).toBeLessThan(out.indexOf("Los Nevados"));
    expect(out.indexOf("Los Nevados")).toBeLessThan(out.indexOf("Ciudad Jardín"));
    expect(out).toContain("37,8");
    expect(out).toContain("+6,2");
    expect(out).toContain("\u221210,8");
    expect(out).toContain("+11,7");
    expect(out.match(/data-outside="true"/g)).toHaveLength(2);
    expect(out).toContain("fuera del margen");
    expect(out).toContain("169 partidos con el xG de los dos equipos; 1 sin xG queda fuera");
    expect(out).toContain(NOTE);
    expect(out).toContain("Cómo se calcula");
    expect(out).toContain(FORMULA);
    expect(out).toContain("sticky left-0");
  });

  test("no line for matches without xG when there are none", () => {
    setLocale("es");
    const out = renderToStaticMarkup(<ExpectedTableView data={table({ without_xg: 0 })} />);
    expect(out).toContain("169 partidos con el xG de los dos equipos");
    expect(out).not.toContain("sin xG");
  });

  test("in English", () => {
    setLocale("en");
    const out = renderToStaticMarkup(<ExpectedTableView data={table()} />);
    expect(out).toContain("Expected points from the xG of each match");
    expect(out).toContain("169 matches with both teams&#x27; xG; 1 without xG is left out");
    // the label and the note the API writes in Spanish (UX-426)
    expect(out).toContain(">xG of each match<");
    expect(out).toContain("neither a forecast nor a sign of value.");
    expect(out).not.toContain(NOTE);
    expect(out).toContain("How it is computed");
    setLocale("es");
  });
});
