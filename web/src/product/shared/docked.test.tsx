/// <reference types="bun" />
/** The points a decision took from a club, under its table (UX-574). */
import { afterAll, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { TableRow } from "@/lib/api/v1/types_center";
import { setLocale } from "@/lib/i18n";
import { DockedNote } from "./StandingsTable";

afterAll(() => setLocale("es"));

const club = (rank: number, team: string, wins: number, draws: number, points: number): TableRow =>
  ({
    team_id: rank,
    team,
    rank,
    played: 18,
    wins,
    draws,
    losses: 18 - wins - draws,
    goals_for: 20,
    goals_against: 20,
    points,
    form: null,
    group: null,
  }) as TableRow;

const words = (html: string) => />([^<]+)</.exec(html)?.[1];
const LENS = club(1, "Lens", 12, 3, 39);
const MARSEILLE = club(7, "Marseille", 8, 3, 26);
const CLUJ = club(8, "CFR Cluj", 7, 3, 13);

test("one club in a sentence, several in a list, and nothing when every row adds up", () => {
  setLocale("es");
  const said = (rows: TableRow[]) => words(renderToStaticMarkup(<DockedNote rows={rows} />));
  expect(said([LENS, MARSEILLE])).toBe("A Marseille le descontaron 1 punto.");
  expect(said([LENS, CLUJ])).toBe("A CFR Cluj le descontaron 11 puntos.");
  expect(said([LENS, MARSEILLE, CLUJ])).toBe("Puntos descontados: Marseille, 1 · CFR Cluj, 11.");
  expect(renderToStaticMarkup(<DockedNote rows={[LENS]} />)).toBe("");
  setLocale("en");
  expect(said([LENS, MARSEILLE])).toBe("Marseille had 1 point deducted.");
  expect(said([LENS, CLUJ])).toBe("CFR Cluj had 11 points deducted.");
  expect(said([LENS, MARSEILLE, CLUJ])).toBe("Points deducted: Marseille, 1 · CFR Cluj, 11.");
});

test("a part of a table names only the clubs it draws, and is judged by the whole", () => {
  setLocale("es");
  const whole = [LENS, club(2, "Lille", 10, 5, 35), MARSEILLE, CLUJ];
  const part = (rows: TableRow[]) => renderToStaticMarkup(<DockedNote rows={rows} whole={whole} />);
  expect(words(part([MARSEILLE]))).toBe("A Marseille le descontaron 1 punto.");
  expect(part([LENS])).toBe("");
});
