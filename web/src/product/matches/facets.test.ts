/// <reference types="bun" />
import { afterAll, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import en from "@/locales/en/matches.json";
import es from "@/locales/es/matches.json";
import {
  categoriesOf,
  countryKey,
  countryOptions,
  genderOf,
  inFacets,
  matchesTeam,
  matchesTeamOrCompetition,
  playing,
  WORLD,
} from "./facets";

afterAll(() => setLocale("es"));

const comp = (over: Record<string, unknown>) =>
  ({
    id: 1,
    name: "La Liga",
    country: "Spain",
    country_code: "ES",
    competition_type: "domestic_league",
    ...over,
  }) as never;

describe("country, category and team (REVIEW points 3 and 11)", () => {
  test("a competition's categories: its type, plus women's or youth by name", () => {
    expect(categoriesOf(comp({}))).toEqual(["league"]);
    expect(
      categoriesOf(
        comp({ name: "Primera División Femenina", competition_type: "domestic_league" }),
      ),
    ).toEqual(["league", "women"]);
    expect(
      categoriesOf(comp({ name: "UEFA U19 Championship", competition_type: "international" })),
    ).toEqual(["international", "youth"]);
    expect(categoriesOf(comp({ name: "Copa del Rey", competition_type: "domestic_cup" }))).toEqual([
      "cup",
    ]);
    expect(genderOf({ name: "NWSL" })).toBe("women");
    expect(genderOf({ name: "Premier League" })).toBe("men");
  });

  test("women's and youth football by its name in both languages: whatever the dictionary calls it (UX-548)", () => {
    // a key is the stored name («friendlies_women», «uefa_u21_championship»); its words are what the page and the filters read
    const women = /women|femin|femen|frauen/;
    const youth = /(?:^|_)u(?:1[5-9]|2[0-3])(?:_|$)|professional_development/;
    for (const words of [es, en]) {
      const names = [
        ...Object.entries(words.tournament),
        ...Object.values(words.domestic).flatMap((of) => Object.entries(of)),
      ];
      const missed = (key: RegExp, category: string) =>
        names
          .filter(([k]) => key.test(k))
          .map(([, name]) => name)
          .filter((name) => !categoriesOf(comp({ name })).includes(category as never));
      expect(missed(women, "women")).toEqual([]);
      expect(missed(youth, "youth")).toEqual([]);
    }
    // the ones that keep their own name, and a league of reserves
    expect(genderOf({ name: "Liga MX Femenil" })).toBe("women");
    expect(genderOf({ name: "Liga MX" })).toBe("men");
    for (const name of [es, en].map((w) => w.domestic.singapore.premier_league_2))
      expect(categoriesOf(comp({ name }))).toContain("youth");
  });

  test("a country is one, stored with its code or without it (UX-548)", () => {
    for (const [country, country_code] of [
      ["France", "FR"],
      ["Russia", "RU"],
      ["Serbia", "RS"],
      ["Germany", "DE"],
      ["Myanmar", "MM"],
      ["Hong-Kong", "HK"],
    ] as const)
      expect(countryKey({ country, country_code: null })).toBe(country_code);
  });

  test("world competitions file as international; countries sort by name, international last", () => {
    expect(countryKey({ country: "World", country_code: null })).toBe(WORLD);
    const opts = countryOptions(
      [
        { competition: comp({ country: "World", country_code: null }) },
        { competition: comp({ country: "Spain", country_code: "ES" }) },
        { competition: comp({ country: "Colombia", country_code: "CO" }) },
        { competition: comp({ country: "Spain", country_code: "ES" }) },
      ],
      "es",
      "Internacional",
    );
    expect(opts.map((o) => [o.key, o.count])).toEqual([
      ["CO", 1],
      ["ES", 2],
      [WORLD, 1],
    ]);
  });

  test("a country is one option, with its code stored or not, in the reader's language (UX-351)", () => {
    // production, 21-dic: «England (1)» beside «Inglaterra (1)», «Saudi-Arabia (3)» beside «Arabia Saudí (2)», «India» twice
    const bare = { competition: comp({ id: 277, country: "England", country_code: null }) };
    const opts = countryOptions(
      [
        bare,
        { competition: comp({ country: "England", country_code: "GB-ENG" }) },
        { competition: comp({ country: "Saudi-Arabia", country_code: "SA" }) },
        { competition: comp({ country: "Saudi-Arabia", country_code: null }) },
        { competition: comp({ country: "India", country_code: null }) },
        { competition: comp({ country: "India", country_code: "IN" }) },
        { competition: comp({ country: "Nowhereland", country_code: null }) },
      ],
      "es",
      "Internacional",
    );
    expect(opts.map((o) => [o.key, o.label, o.count])).toEqual([
      ["SA", "Arabia Saudí", 2],
      ["IN", "India", 2],
      ["GB-ENG", "Inglaterra", 2],
      ["nowhereland", "Nowhereland", 1],
    ]);
    const m = { ...bare, home: { name: "Redditch United" }, away: { name: "Worcester City" } };
    const f = { country: "GB-ENG", category: null, competition: null, query: "" };
    expect(inFacets(m as never, f)).toBe(true);
    expect(inFacets(m as never, { ...f, country: null, query: "inglaterra" })).toBe(true);
  });

  test("the team search reads team names only, without accents", () => {
    const m = { home: { name: "Atlético Nacional" }, away: { name: "Millonarios" } } as never;
    expect(matchesTeam(m, "atletico nac")).toBe(true);
    expect(matchesTeam(m, "liga")).toBe(false);
  });

  test("all facets together", () => {
    const m = {
      competition: comp({ id: 9, name: "Liga F", country: "Spain", country_code: "ES" }),
      home: { name: "Barcelona" },
      away: { name: "Levante" },
    } as never;
    const none = { country: null, category: null, competition: null, query: "" };
    expect(inFacets(m, { ...none, country: "ES", category: "women", query: "barce" })).toBe(true);
    expect(inFacets(m, { ...none, country: "CO" })).toBe(false);
    expect(inFacets(m, { ...none, category: "cup" })).toBe(false);
    expect(inFacets(m, { ...none, competition: 9 })).toBe(true);
    expect(inFacets(m, { ...none, competition: 10 })).toBe(false);
  });
});

describe("one search box for a team or a competition (plan Partidos, P6)", () => {
  const m = {
    competition: comp({ name: "La Liga", country: "Spain", country_code: "ES" }),
    home: { name: "Real Betis" },
    away: { name: "Atlético de Madrid" },
  } as never;

  test("a team, a competition by its name, or by its country in either language", () => {
    setLocale("es");
    expect(matchesTeamOrCompetition(m, "betis")).toBe(true);
    expect(matchesTeamOrCompetition(m, "atletico")).toBe(true);
    expect(matchesTeamOrCompetition(m, "la liga")).toBe(true);
    expect(matchesTeamOrCompetition(m, "españa")).toBe(true);
    expect(matchesTeamOrCompetition(m, "spain")).toBe(true);
    expect(matchesTeamOrCompetition(m, "liga betis")).toBe(true);
    expect(matchesTeamOrCompetition(m, "")).toBe(true);
    expect(matchesTeamOrCompetition(m, "bundesliga")).toBe(false);
    expect(matchesTeamOrCompetition(m, "betis bundesliga")).toBe(false);
  });

  test("En vivo keeps its team-only search", () => {
    expect(matchesTeam(m, "la liga")).toBe(false);
  });

  test("«arsenal femenino» is Arsenal W, in both lists, and never the men's Arsenal (UX-549)", () => {
    const side = (name: string) => ({ id: 1, name, logo_url: null }) as never;
    const women = { competition: comp({}), home: side("Arsenal W"), away: side("West Ham W") };
    const men = { competition: comp({}), home: side("Arsenal"), away: side("West Ham") };
    for (const typed of ["arsenal femenino", "west ham femen", "arsenal w"]) {
      expect(matchesTeamOrCompetition(women, typed)).toBe(true);
      expect(matchesTeam(women, typed)).toBe(true);
    }
    expect(matchesTeamOrCompetition(men, "arsenal femenino")).toBe(false);
    expect(matchesTeam(men, "arsenal femenino")).toBe(false);
  });
});

describe("a facet that does not play that day is ignored (plan Partidos, P2)", () => {
  test("kept while it is among the day's options, dropped otherwise", () => {
    const options = [{ key: "league" }, { key: "cup" }];
    expect(playing("cup", options)).toBe("cup");
    expect(playing("women", options)).toBeNull();
    expect(playing(null, options)).toBeNull();
    expect(playing(7, [{ key: 7 }])).toBe(7);
    expect(playing(8, [{ key: 7 }])).toBeNull();
  });
});
