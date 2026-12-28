/// <reference types="bun" />
/**
 * «Temporada a temporada» (UX-566) without a browser: a line for each season with a club, its competitions under it, what is added and what is not, and what is
 * said of the seasons without figures.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { CareerSeason } from "@/lib/api/v1/types_career";
import { nationsInWords } from "@/lib/api/v1/nations";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { linesOf, seasonName, sumOf, totalOf, yearsSaid } from "./career";
import { CareerSeasonsView } from "./CareerSeasons";

setLocale("es");
afterAll(() => setLocale("es"));

const row = (more: Partial<CareerSeason>): CareerSeason => ({
  season: 2025,
  crosses_year: true,
  competition: "La Liga",
  competition_id: 12,
  competition_country: "Spain",
  friendly: false,
  national: false,
  team: "Real Ejemplo",
  team_id: 345,
  team_logo: null,
  appearances: 30,
  starts: 28,
  minutes: 2500,
  goals: 12,
  assists: 6,
  yellow_cards: 3,
  red_cards: 0,
  penalties_scored: 2,
  goals_conceded: null,
  saves: null,
  rating: "7.42",
  ...more,
});
const CUP = row({
  competition: "Champions League",
  competition_id: 2,
  appearances: 8,
  starts: 7,
  minutes: 610,
  goals: 3,
  assists: null,
  yellow_cards: 1,
  rating: null,
});
const FRIENDLY = row({
  competition: "Friendlies Clubs",
  competition_id: null,
  competition_country: "World",
  friendly: true,
  appearances: 4,
  starts: 2,
  minutes: 200,
  goals: 5,
  assists: 1,
});
const LENT = row({
  team: "Club Prestado",
  team_id: null,
  crosses_year: false,
  competition: "Primera A",
  competition_id: null,
  competition_country: "Colombia",
  appearances: 11,
  goals: 1,
  assists: 0,
});
const SIDE = row({
  national: true,
  team: "Colombia",
  team_id: 77,
  competition: "Friendlies",
  competition_id: 9,
  competition_country: "World",
  friendly: true,
  appearances: 3,
  goals: 1,
  assists: 0,
});
const OLD = row({
  season: 2016,
  competition: null,
  competition_id: null,
  appearances: 20,
  starts: null,
  minutes: null,
  goals: 4,
  assists: null,
  yellow_cards: null,
  red_cards: null,
  rating: null,
});
const ALL = [row({}), CUP, FRIENDLY, LENT, SIDE, OLD];

const words = (html: string) =>
  html
    .replaceAll("><", "> <")
    .split(/<[^>]*>/)
    .join(" ")
    .replace(/\s+/g, " ")
    .trim();
const draw = async (seasons: CareerSeason[], missing: number[] = [], keeper = false) =>
  renderPage(<CareerSeasonsView career={{ seasons, missing }} keeper={keeper} />);

describe("the lines", () => {
  test("a season with a club is one, with its competitions; a loan in the same season is another", () => {
    const lines = linesOf(ALL, false);
    expect(lines.map((l) => [l.name, l.team, l.rows.length])).toEqual([
      ["2025-26", "Real Ejemplo", 3],
      ["2025", "Club Prestado", 1],
      ["2016-17", "Real Ejemplo", 1],
    ]);
    expect(lines[0]?.sum).toMatchObject({ appearances: 38, starts: 35, goals: 15, assists: 6 });
  });

  test("a club's friendlies are never added; a national side's are, and a season of friendlies alone is not one", () => {
    expect(linesOf([FRIENDLY], false)).toEqual([]);
    expect(linesOf(ALL, true)[0]?.sum.appearances).toBe(3);
    expect(totalOf(linesOf(ALL, false)).goals).toBe(15 + 1 + 4);
  });

  test("what nobody recorded is not a 0", () => {
    expect(sumOf([OLD]).assists).toBeNull();
    expect(sumOf([row({}), CUP]).assists).toBe(6);
    expect(sumOf([]).appearances).toBeNull();
  });

  test("a season says both years only where it has them", () => {
    expect(seasonName(2025, true)).toBe("2025-26");
    expect(seasonName(1999, true)).toBe("1999-00");
    expect(seasonName(2025, false)).toBe("2025");
    expect(seasonName(2025, null)).toBe("2025");
  });

  test("years in a row are said as one", () => {
    expect(yearsSaid([2009, 2008, 2003, 2005, 2004, 2012])).toEqual([
      "2003–2005",
      "2008",
      "2009",
      "2012",
    ]);
    expect(yearsSaid([])).toEqual([]);
  });
});

describe("the block", () => {
  test("the total of the clubs, what it is of, and the way to his national side", async () => {
    const html = await draw(ALL, [2015, 2014, 2013]);
    const said = words(html);
    expect(said).toContain(
      "Temporada a temporada Clubes Selección En 2 temporadas con cifras partidos 69 goles 20 asistencias 6",
    );
    expect(said).toContain("Faltan sus cifras de 2013–2015.");
    expect(html.match(/data-testid="career-season"/g)).toHaveLength(3);
    expect(html).not.toContain("Friendlies"); // closed: its competitions are not drawn yet
    expect(html.match(/aria-expanded="false"/g)).toHaveLength(3);
  });

  test("with nothing missing it is his whole career, and nothing is said of a gap", async () => {
    const html = await draw([row({})]);
    expect(words(html)).toContain("En toda su carrera");
    expect(html).not.toContain("career-missing");
    expect(html).not.toContain("career-side"); // clubs alone: nothing to choose
  });

  test("the gaps are his clubs': beside a national side none is said, nor that it is all of it", async () => {
    const html = await draw([SIDE], [2015]);
    expect(words(html)).toContain("En 1 temporada con cifras partidos 3");
    expect(html).not.toContain("career-missing");
    expect(words(await draw([SIDE]))).not.toContain("En toda su carrera");
  });

  test("a goalkeeper's own figures, and no goals of his", async () => {
    const html = await draw([row({ goals_conceded: 31, saves: 88 })], [], true);
    const said = words(html);
    expect(said).toContain("goles recibidos");
    expect(said).toContain("88");
    expect(said).not.toContain("asistencias");
  });

  test("a long career is drawn in part, with the way to all of it", async () => {
    const long = Array.from({ length: 18 }, (_, i) => row({ season: 2025 - i }));
    const html = await draw(long);
    expect(html.match(/data-testid="career-season"/g)).toHaveLength(10);
    expect(html).toContain('data-testid="career-all"');
  });

  test("without a season there is no block", async () => {
    expect(await draw([], [2020])).not.toContain("player-career-seasons");
    expect(await draw([FRIENDLY])).not.toContain("player-career-seasons");
  });
});

test("the names come in the reader's language", () => {
  const [club, side] = nationsInWords({
    seasons: [
      structuredClone(FRIENDLY),
      row({
        national: true,
        team: "Germany",
        competition: "World Cup",
        competition_country: "World",
      }),
    ],
  }).seasons;
  expect(club?.competition).toBe("Amistosos de clubes");
  expect([side?.team, side?.competition]).toEqual(["Alemania", "Mundial"]);
});
