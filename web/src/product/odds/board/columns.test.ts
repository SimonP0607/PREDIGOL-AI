/// <reference types="bun" />
/** How a market's prices are laid out (UX-514): the columns named once, the longest markets cut, the lines on offer and the notes of a row. */
import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { BOOKMAKERS, COMPETITIONS, FAKE_NOW, fakeRows, MARKETS } from "../data/fake";
import { columnsOf, LONG, mainColumns, shownPrices } from "./columns";
import { splitLines } from "./LineChips";
import { joinDay } from "./model";
import { notesOf } from "./notes";

setLocale("es");
beforeAll(() => setTimeZone("UTC"));
afterAll(() => setLocale("es"));

const names = new Map(BOOKMAKERS.map((b) => [b.id, b.name]));

function linesOf(key: string, line = "main") {
  const market = Object.values(MARKETS)
    .flat()
    .find((m) => m.key === key)!;
  return joinDay([
    {
      key,
      pages: [
        {
          market,
          period: "FT",
          rows: fakeRows(key, "FT", line),
          total: 5,
          next_cursor: null,
          competitions: COMPETITIONS,
          bookmakers: BOOKMAKERS,
          generated_at: "",
        },
      ],
    },
  ]).lines;
}

describe("the columns", () => {
  test("the three main markets: the figure of the goals is said once, over «Más» and «Menos»", () => {
    expect(mainColumns().map((c) => [c.title, c.labels])).toEqual([
      ["Quién gana", ["Local", "Empate", "Visitante"]],
      ["2,5 goles", ["Más", "Menos"]],
      ["Ambos marcan", ["Sí", "No"]],
    ]);
  });

  test("named once while every match has the same selections at the same line", () => {
    expect(columnsOf("result.1x2", linesOf("result.1x2")).labels).toEqual([
      "Local",
      "Empate",
      "Visitante",
    ]);
    expect(columnsOf("goals.total", linesOf("goals.total", "2.5")).labels).toEqual([
      "Más de 2,5",
      "Menos de 2,5",
    ]);
  });

  test("each match at its own line, and a market of many prices: every price carries its words", () => {
    expect(columnsOf("result.asian_handicap", linesOf("result.asian_handicap"))).toMatchObject({
      size: 2,
      labels: null,
    });
    expect(columnsOf("goals.correct_score", linesOf("goals.correct_score"))).toMatchObject({
      size: LONG,
      labels: null,
    });
    expect(columnsOf("result.1x2", [])).toMatchObject({ size: 0, labels: null });
  });

  test("of a long market a row shows the most likely, the rest where its match opens", () => {
    const cell = linesOf("goals.correct_score")[0]!.cells["goals.correct_score"]!;
    expect(cell.prices.length).toBeGreaterThan(LONG);
    const shown = shownPrices(cell).map((p) => Number(p?.best_odds));
    expect(shown).toHaveLength(LONG);
    expect(shown).toEqual([...shown].sort((a, b) => a - b));
    const rest = Math.min(
      ...cell.prices
        .map((p) => Number(p?.best_odds))
        .sort((a, b) => a - b)
        .slice(LONG),
    );
    expect(rest).toBeGreaterThanOrEqual(shown.at(-1)!);
  });
});

test("the lines a parlay takes come first; without any of them, all at once", () => {
  expect(splitLines([1, 1.5, 2, 2.25, 2.5, 3.5])).toEqual({
    first: [1.5, 2.5, 3.5],
    rest: [1, 2, 2.25],
  });
  expect(splitLines([8.5, 9.5])).toEqual({ first: [8.5, 9.5], rest: [] });
  expect(splitLines([1, 2])).toEqual({ first: [1, 2], rest: [] });
  expect(splitLines([-1.5, -0.5, 0, 0.5])).toEqual({ first: [-1.5, -0.5, 0.5], rest: [0] });
});

describe("why a price does not go to the parlay, under its match", () => {
  const notes = (key: string, id: number) =>
    notesOf(
      linesOf(key)
        .filter((l) => l.id === id)
        .flatMap((l) => l.cells[key] ?? []),
      names,
      FAKE_NOW,
    );

  test("late: how old they are, once for the whole row", () => {
    expect(notes("result.1x2", 7821)).toEqual([
      { kind: "late", text: "Cuotas de hace 7 h: no entran en tu parlay." },
    ]);
  });

  test("far above the rest: which price, whose, and why", () => {
    const [n, ...more] = notes("result.1x2", 7822);
    expect(more).toEqual([]);
    expect(n?.kind).toBe("outlier");
    expect(n?.text).toMatch(
      /^\d+,\d\d de \w+ está muy por encima de las demás: puede ser un error/,
    );
  });

  test("a quarter line; a market only to look at says it once, over the list, and not in every row", () => {
    expect(notes("result.asian_handicap", 7819).map((n) => n.kind)).toEqual(["quarter"]);
    expect(notes("corners.total", 7819)).toEqual([]);
    expect(notes("result.1x2", 7819)).toEqual([]);
  });
});
