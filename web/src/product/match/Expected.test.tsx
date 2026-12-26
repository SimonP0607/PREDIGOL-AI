/// <reference types="bun" />
/**
 * «Lo que pasó y lo que se esperaba» (UX-505): one line for who won, how many goals and whether both scored, with the chance PrediGol
 * gave to what happened and the bookmakers' beside it. When PrediGol saw something else as likelier it says what, with its chance.
 * Nothing is made up: a market neither of them spoke of is left out, and so are the bookmakers for who sees no prices.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { ForecastMarket } from "@/lib/api/v1/types_forecast";
import type { AfterMatch } from "@/lib/api/v1/types_knowledge";
import { setLocale } from "@/lib/i18n";
import { ExpectedTable, expectedRows } from "./Expected";

afterEach(() => setLocale("es"));
const SIDES = { home: "Millonarios", away: "Santa Fe" };
/** Intl writes «55 %» with a no-break space: compared as plain spaces. */
const plain = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

function market(
  key: string,
  line: string,
  chances: Record<string, string>,
  over: Partial<ForecastMarket> = {},
): ForecastMarket {
  const top = Object.entries(chances).sort((a, b) => Number(b[1]) - Number(a[1]))[0]![0];
  return {
    market: key,
    line,
    family: key,
    model: null,
    calibration: "CALIBRATED",
    basis: "champion",
    known_at: "2031-06-16T12:00:00Z",
    data_cutoff_at: "2031-06-16T11:00:00Z",
    outcomes: Object.entries(chances).map(([selection, probability]) => ({
      selection,
      probability,
      low: null,
      high: null,
      likely: selection === top,
    })),
    ...over,
  };
}

const MARKETS = [
  market("BTTS", "0", { Yes: "0.4400", No: "0.5600" }),
  market("OU", "1.5", { Over: "0.7000", Under: "0.3000" }),
  market("OU", "2.5", { Over: "0.4600", Under: "0.5400" }),
  market("1X2", "0", { Home: "0.4800", Draw: "0.2700", Away: "0.2500" }),
];

/** The bookmakers' closing figures of the three markets, as `/knowledge` serves them. */
const AFTER = {
  result: {
    data: { reg: [2, 1], outcome: "Home", total: 3, btts: true, decided_by: "regulation" },
  },
  market: {
    data: {
      markets: {
        "1X2": {
          line: null,
          books: 6,
          minutes_to_kickoff: 20,
          probabilities: { Home: ["0.5", "0.51"], Draw: ["0.25", "0.26"], Away: ["0.25", "0.23"] },
        },
        OU: {
          line: 2.5,
          books: 6,
          minutes_to_kickoff: 20,
          probabilities: { Over: ["0.5", "0.49"], Under: ["0.5", "0.51"] },
        },
      },
    },
  },
} as unknown as AfterMatch;

describe("what happened, and the chance each gave it", () => {
  test("the three questions in their order: who won, how many goals, whether both scored", () => {
    const rows = expectedRows({ home: 2, away: 1 }, SIDES, MARKETS, AFTER);
    expect(rows.map((r) => r.did)).toEqual([
      "Ganó Millonarios",
      "Más de 2,5 goles",
      "Marcaron los dos",
    ]);
    expect(rows.map((r) => r.model)).toEqual([0.48, 0.46, 0.44]);
    expect(rows.map((r) => r.houses)).toEqual([0.51, 0.49, null]);
    expect(rows.map((r) => r.hit)).toEqual([true, false, false]);
  });

  test("what it saw likelier instead is said in a sentence, with its chance", () => {
    const said = (score: { home: number; away: number }) =>
      expectedRows(score, SIDES, MARKETS, null).map((r) => r.instead && plain(r.instead));
    expect(said({ home: 2, away: 1 })).toEqual([
      null,
      "PrediGol veía más probable que hubiera menos de 2,5 goles (54 %)",
      "PrediGol veía más probable que no marcaran los dos (56 %)",
    ]);
    expect(said({ home: 0, away: 0 })[0]).toBe(
      "PrediGol veía más probable que ganara Millonarios (48 %)",
    );
    const other = [
      market("1X2", "0", { Home: "0.3000", Draw: "0.3800", Away: "0.3200" }),
      market("OU", "2.5", { Over: "0.6000", Under: "0.4000" }),
      market("BTTS", "0", { Yes: "0.6100", No: "0.3900" }),
    ];
    expect(
      expectedRows({ home: 1, away: 0 }, SIDES, other, null).map((r) => plain(r.instead ?? "")),
    ).toEqual([
      "PrediGol veía más probable el empate (38 %)",
      "PrediGol veía más probable que hubiera más de 2,5 goles (60 %)",
      "PrediGol veía más probable que marcaran los dos (61 %)",
    ]);
  });

  test("a market neither spoke of is left out; without a forecast there is still the bookmakers'", () => {
    expect(expectedRows({ home: 2, away: 1 }, SIDES, [], null)).toEqual([]);
    const only = expectedRows({ home: 2, away: 1 }, SIDES, [], AFTER);
    expect(only.map((r) => r.market)).toEqual(["1X2", "OU"]);
    expect(only.every((r) => r.model === null && r.hit === null && r.instead === null)).toBe(true);
  });
});

describe("the table", () => {
  const draw = (rows: ReturnType<typeof expectedRows>, houses: boolean) =>
    renderToStaticMarkup(<ExpectedTable rows={rows} houses={houses} />);

  test("a row says what happened and both chances; what came true is marked, in words too", () => {
    const html = draw(expectedRows({ home: 2, away: 1 }, SIDES, MARKETS, AFTER), true);
    const text = plain(html);
    expect(text).toContain("Lo que pasó PrediGol Las casas");
    expect(text).toContain("Ganó Millonarios · PrediGol lo veía más probable 48 % 51 %");
    expect(text).toContain("44 % —");
    expect(text).toContain("Qué probabilidad le daba cada uno antes del partido.");
    expect(text).not.toContain("≈");
    expect((html.match(/data-hit="true"/g) ?? []).length).toBe(1);
    expect((html.match(/data-hit="false"/g) ?? []).length).toBe(2);
  });

  test("without the bookmakers («Solo fútbol», or none read): their column is not there, nor in the note", () => {
    const text = plain(draw(expectedRows({ home: 2, away: 1 }, SIDES, MARKETS, null), false));
    expect(text).not.toContain("casas");
    expect(text).toContain("Qué probabilidad le daba PrediGol antes del partido.");
  });

  test("a forecast not checked against results yet carries «≈», and the note says what it is", () => {
    const rows = expectedRows(
      { home: 2, away: 1 },
      SIDES,
      [market("1X2", "0", { Home: "0.6", Away: "0.4" }, { calibration: "UNCALIBRATED" })],
      null,
    );
    const text = plain(draw(rows, false));
    expect(text).toContain("≈ 60 %");
    expect(text).toContain("Con ≈, el pronóstico era preliminar.");
  });

  test("in English", () => {
    setLocale("en");
    const text = plain(draw(expectedRows({ home: 0, away: 1 }, SIDES, MARKETS, AFTER), true));
    expect(text).toContain("Santa Fe won");
    expect(text).toContain("PrediGol saw a Millonarios win as likelier (48%)");
    expect(text).not.toMatch(/Ganó|goles|casas/);
  });
});
