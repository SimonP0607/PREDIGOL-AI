/// <reference types="bun" />
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { nationsInWords } from "./nations";

afterEach(() => setLocale("es"));

describe("the national sides of an answer, in the reader's language (UX-354)", () => {
  test("the two sides of a match, however the answer writes them", () => {
    setLocale("es");
    expect(
      nationsInWords({
        data: [
          { id: 1, home: { id: 3, name: "Denmark" }, away: { id: 4, name: "Norway" } },
          { id: 2, home: "Peru", away: "Congo DR" },
          { team: "Norway", opponent: "Wales", minutes: 90 },
          { team: { name: "Brazil U20" }, opponent: { name: "Ivory Coast U20" } },
        ],
      }).data,
    ).toEqual([
      { id: 1, home: { id: 3, name: "Dinamarca" }, away: { id: 4, name: "Noruega" } },
      { id: 2, home: "Perú", away: "RD del Congo" },
      { team: "Noruega", opponent: "Gales", minutes: 90 },
      { team: { name: "Brasil Sub-20" }, opponent: { name: "Costa de Marfil Sub-20" } },
    ]);
  });

  test("a table or a list where every team is a country, and a team the API marks as national", () => {
    setLocale("es");
    expect(nationsInWords([{ team: "Germany W" }, { team: "Spain W" }])).toEqual([
      { team: "Alemania Femenina" },
      { team: "España Femenina" },
    ]);
    // his seasons: with his club and with his country
    expect(
      nationsInWords([
        { team: "Manchester City", national: false },
        { team: "Norway", national: true },
      ]),
    ).toEqual([
      { team: "Manchester City", national: false },
      { team: "Noruega", national: true },
    ]);
    // his matches of one national competition
    expect(
      nationsInWords([
        { team: "Norway", opponent: "Italy" },
        { team: "Norway", opponent: "Israel" },
      ]),
    ).toEqual([
      { team: "Noruega", opponent: "Italia" },
      { team: "Noruega", opponent: "Israel" },
    ]);
  });

  test("a club keeps its name, even one that shares it with a country", () => {
    setLocale("es");
    const clubs = [
      { home: { name: "Chile" }, away: { name: "Colo Colo" } },
      { home: "Arsenal", away: "Chelsea" },
      { team: "Jordan", opponent: "Al-Faisaly" },
      { team: "Mexico" },
      { squad: [{ team: "Monaco" }, { team: "Monaco" }] },
      { home: "Monaco", away: "Lyon" },
    ];
    expect(nationsInWords(structuredClone(clubs))).toEqual(clubs);
  });

  test("the page of a national side: its name and its rivals', named one by one", () => {
    setLocale("es");
    // /teams/{id}
    expect(
      nationsInWords({
        team: { id: 1, name: "Norway", country: "Norway" },
        next: { home: true, opponent: { name: "England" } },
      }),
    ).toEqual({
      team: { id: 1, name: "Noruega", country: "Norway" },
      next: { home: true, opponent: { name: "Inglaterra" } },
    } as never);
    // C-09
    expect(
      nationsInWords({
        kind: "national_team",
        team: {
          header: { kind: "national_team", name: "Norway U19", country: "Norway" },
          form: { items: [{ opponent: { name: "Wales U19" } }] },
        },
      }),
    ).toEqual({
      kind: "national_team",
      team: {
        header: { kind: "national_team", name: "Noruega Sub-19", country: "Norway" },
        form: { items: [{ opponent: { name: "Gales Sub-19" } }] },
      },
    });
    // C-13, and a club of the Champions League that is named like a country
    const entity = (name: string, rival: string) => ({
      competition: { competition: { name: "World Cup" }, country: "World" },
      team: { team: { name }, series: [{ opponent: { name: rival } }] },
    });
    expect(nationsInWords(entity("Norway", "Brazil")).team).toEqual({
      team: { name: "Noruega" },
      series: [{ opponent: { name: "Brasil" } }],
    });
    expect(nationsInWords(entity("Monaco", "Paris Saint Germain")).team.team.name).toBe("Monaco");
  });

  test("the favourites and the search", () => {
    setLocale("es");
    expect(
      nationsInWords([
        { id: 1, name: "Norway", country: "Norway" },
        { id: 2, name: "Monaco", country: "France" },
        { id: 3, name: "Atlético Nacional", country: "Colombia" },
      ]).map((x) => x.name),
    ).toEqual(["Noruega", "Monaco", "Atlético Nacional"]);
    expect(
      nationsInWords([
        { kind: "national_team", label: "Norway U21", sublabel: "Norway" },
        { kind: "competition", label: "World Cup", sublabel: "World" },
        { id: 7, label: "Denmark v Norway", sublabel: "UEFA Nations League", kickoff_at: "x" },
        { id: 8, label: "Arsenal v Chelsea", sublabel: "Premier League", kickoff_at: "x" },
      ]),
    ).toEqual([
      { kind: "national_team", label: "Noruega Sub-21", sublabel: "Noruega" },
      { kind: "competition", label: "Mundial", sublabel: "World" },
      {
        id: 7,
        label: "Dinamarca v Noruega",
        sublabel: "Liga de Naciones de la UEFA",
        kickoff_at: "x",
      },
      { id: 8, label: "Arsenal v Chelsea", sublabel: "Premier League", kickoff_at: "x" },
    ]);
  });

  test("their tournaments, however the answer names the competition; a club's league keeps its name", () => {
    setLocale("es");
    expect(
      nationsInWords([
        { competition: "World Cup - Qualification South America" },
        { competition: { id: 85, name: "Friendlies", country: "World" } },
        { competition_name: "Euro Championship", last_competition: "Copa America" },
        { id: 97, name: "World Cup - Qualification Europe", country: "World" },
        { competition: { name: "Serie A", country: "Italy" } },
        { competition: "UEFA Champions League" },
        { id: 3, name: "Friendlies" },
      ]),
    ).toEqual([
      { competition: "Eliminatorias Sudamericanas" },
      { competition: { id: 85, name: "Amistosos de selecciones", country: "World" } },
      { competition_name: "Eurocopa", last_competition: "Copa América" },
      { id: 97, name: "Eliminatorias al Mundial · Europa", country: "World" },
      { competition: { name: "Serie A", country: "Italy" } },
      { competition: "UEFA Champions League" },
      { id: 3, name: "Friendlies" },
    ]);
  });

  test("in English, the name of the game; and nothing breaks on what is not a match", () => {
    setLocale("en");
    expect(nationsInWords({ home: "Czech Republic", away: "Congo DR" })).toEqual({
      home: "Czechia",
      away: "DR Congo",
    });
    expect(nationsInWords(null)).toBeNull();
    expect(nationsInWords([])).toEqual([]);
    expect(nationsInWords("Peru")).toBe("Peru");
    expect(nationsInWords({ home: null, away: null, team: undefined })).toEqual({
      home: null,
      away: null,
      team: undefined,
    });
  });
});
