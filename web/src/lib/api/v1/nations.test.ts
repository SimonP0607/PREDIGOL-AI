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

  test("who won a tournament of countries and who lost its final, and who leads each of its groups (UX-634)", () => {
    const cup = nationsInWords({
      competition: { id: 7, name: "World Cup", country: "World" },
      champion: { id: 9, name: "Spain", logo_url: "/9.png" },
      runner_up: { id: 26, name: "Argentina", logo_url: "/26.png" },
    });
    expect([cup.champion.name, cup.runner_up.name]).toEqual(["España", "Argentina"]);
    const group = nationsInWords({
      leader: { name: "Germany", logo_url: "/25.png" },
      second: { name: "Ivory Coast", logo_url: "/1501.png" },
    });
    expect([group.leader.name, group.second.name]).toEqual(["Alemania", "Costa de Marfil"]);
    const clubs = nationsInWords({
      champion: { id: 1, name: "Barcelona W", logo_url: "/1.png" },
      runner_up: { id: 2, name: "Lyon W", logo_url: "/2.png" },
    });
    expect([clubs.champion.name, clubs.runner_up.name]).toEqual([
      "Barcelona Femenino",
      "Lyon Femenino",
    ]);
  });

  test("a club keeps its name, even one that shares it with a country", () => {
    setLocale("es");
    const clubs = [
      { home: "Arsenal", away: "Chelsea" },
      { squad: [{ team: "Monaco" }, { team: "Monaco" }] },
      { home: "Monaco", away: "Lyon" },
      { team: { id: 16180, name: "Guernsey" } },
      { team: "Isle of Man" },
      { teams: [{ id: 306, name: "Monaco", logo_url: null }] },
    ];
    expect(nationsInWords(structuredClone(clubs))).toEqual(clubs);
    // the women of San Marino's national side, against another country
    expect(nationsInWords({ home: "Malta W", away: "San Marino W" })).toEqual({
      home: "Malta Femenina",
      away: "San Marino Femenina",
    });
  });

  test("a club's women's and age-group sides are named in the reader's language (UX-550)", () => {
    const answers = () => [
      { home: { name: "Monaco U19" }, away: { name: "Lyon U19" } },
      { team: "San Marino W", opponent: "Bologna W" },
      { id: 170094, home: { id: 1, name: "Arsenal W" }, away: { id: 2, name: "Brighton W" } },
      // a list of teams, a club's own page, the ones a reader follows
      [{ id: 1, name: "Santa Fe W", country: "Colombia", logo_url: null }],
      // whom a piece of news names
      { entities: [{ type: "team", id: 3, name: "Millonarios W", image_url: null }] },
      {
        teams: [
          { id: 1, name: "Barcelona W" },
          { id: 2, name: "Barcelona" },
        ],
      },
      { followed: { kind: "team", names: ["Arsenal W", "Arsenal"] } },
      // the search: a team, a player's team, a match
      { kind: "team", id: 1, label: "Chelsea U21", sublabel: "England" },
      { kind: "player", id: 9, label: "A. Bonmatí", sublabel: "Barcelona W" },
      {
        id: 5,
        label: "Arsenal W v Brighton W",
        sublabel: "FA WSL",
        kickoff_at: "2027-01-10T12:30:00Z",
      },
      // «U20» in a tournament's name is the tournament's, which has a crest too
      { id: 8, name: "World Cup - U20", country: "World", logo_url: null },
    ];
    setLocale("es");
    const said = JSON.stringify(nationsInWords(answers()));
    for (const name of [
      "Millonarios Femenino",
      "Monaco Sub-19",
      "San Marino Femenino",
      "Bologna Femenino",
      "Arsenal Femenino",
      "Santa Fe Femenino",
      "Barcelona Femenino",
      "Chelsea Sub-21",
      "Arsenal Femenino v Brighton Femenino",
    ])
      expect(said).toContain(`"${name}"`);
    expect(said).toContain('"name":"Barcelona"');
    expect(said).toContain('"Arsenal Femenino","Arsenal"');
    expect(said).not.toMatch(/ W"| U\d\d"/);
    setLocale("en");
    const english = JSON.stringify(nationsInWords(answers()));
    for (const name of ["Arsenal Women", "Chelsea U21", "Arsenal Women v Brighton Women"])
      expect(english).toContain(`"${name}"`);
    setLocale("es");
  });

  test("a national side named alone, with no rival beside it", () => {
    setLocale("es");
    // the goals of one side, a fact of the reading, the team of a followed player, the team of a news item
    expect(
      nationsInWords({
        match: { home: "Norway", away: "Italy" },
        events: [{ side: "home", team: "Norway" }],
        facts: [{ code: "form", params: { team: "Norway", n: 5 } }],
        players: [
          { id: 1, name: "E. Haaland", team: { id: 3388, name: "Norway" } },
          { id: 2, name: "A. Torres", team: "Arsenal" },
        ],
      }),
    ).toEqual({
      match: { home: "Noruega", away: "Italia" },
      events: [{ side: "home", team: "Noruega" }],
      facts: [{ code: "form", params: { team: "Noruega", n: 5 } }],
      players: [
        { id: 1, name: "E. Haaland", team: { id: 3388, name: "Noruega" } },
        { id: 2, name: "A. Torres", team: "Arsenal" },
      ],
    });
  });

  test("the teams a reader follows and the ones of a tournament; a filter's choices go back as they came", () => {
    setLocale("es");
    const teams = (...names: string[]) => ({ teams: names.map((name, id) => ({ id, name })) });
    expect(nationsInWords(teams("Norway", "Arsenal", "Monaco"))).toEqual(
      teams("Noruega", "Arsenal", "Monaco"),
    );
    expect(nationsInWords(teams("Malta W", "San Marino W"))).toEqual(
      teams("Malta Femenina", "San Marino Femenina"),
    );
    const choices = {
      teams: [{ name: "Norway", count: 3 }],
      nationalities: [{ name: "Norway", players: 12 }],
    };
    expect(nationsInWords(structuredClone(choices))).toEqual(choices);
    // why a match is the reader's
    expect(
      nationsInWords([
        { followed: { kind: "team", names: ["Norway", "Arsenal"] } },
        { followed: { kind: "league", names: ["World Cup", "Serie A"] } },
        { followed: { kind: "player", names: ["Jordan"] } },
      ]),
    ).toEqual([
      { followed: { kind: "team", names: ["Noruega", "Arsenal"] } },
      { followed: { kind: "league", names: ["Mundial", "Serie A"] } },
      { followed: { kind: "player", names: ["Jordan"] } },
    ]);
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
        { kind: "team", label: "USA U18", sublabel: "USA" },
        { kind: "team", label: "Monaco", sublabel: "France" },
        { kind: "player", label: "J. Jordan", sublabel: "Norway" },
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
      { kind: "team", label: "Estados Unidos Sub-18", sublabel: "USA" },
      { kind: "team", label: "Monaco", sublabel: "France" },
      { kind: "player", label: "J. Jordan", sublabel: "Noruega" },
    ]);
  });

  test("whom a piece of news names; a player and a club keep their name (UX-552)", () => {
    const named = (type: string, name: string) => ({ type, id: 1, name, role: "protagonista" });
    expect(
      nationsInWords({
        entities: [
          named("team", "Germany"),
          named("team", "Monaco"),
          named("player", "J. Germany"),
        ],
      }).entities.map((e) => e.name),
    ).toEqual(["Alemania", "Monaco", "J. Germany"]);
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

  test("a name already read in one language is read again in the other", () => {
    const board = () =>
      nationsInWords({ home: "Germany", away: "Spain", competition: "World Cup" });
    setLocale("es");
    expect(board()).toEqual({ home: "Alemania", away: "España", competition: "Mundial" });
    setLocale("en");
    expect(board()).toEqual({ home: "Germany", away: "Spain", competition: "World Cup" });
    setLocale("es");
    expect(board()).toEqual({ home: "Alemania", away: "España", competition: "Mundial" });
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

/** What the provider calls «Cup», «Super Cup» or «FA Cup» is a dozen competitions: each by its country (IA-511). */
describe("a country's competition named with a common noun", () => {
  test("in its badge, in a match and in a list, by its country", () => {
    const answer = {
      data: [
        { id: 242, name: "Cup", country: "Belgium" },
        { id: 1, competition: { id: 196, name: "Super Cup", country: "Spain" }, round: "Final" },
        { competition_name: "FA Cup", competition_country: "Scotland" },
        { competition: "FA Cup", country: "South-Korea" },
        { kind: "competition", label: "Super Cup", sublabel: "Italy" },
        { id: 111, name: "Feminine Division 1", country: "France" },
      ],
    };
    expect(nationsInWords(structuredClone(answer)).data).toEqual([
      { id: 242, name: "Copa de Bélgica", country: "Belgium" },
      {
        id: 1,
        competition: { id: 196, name: "Supercopa de España", country: "Spain" },
        round: "Final",
      },
      { competition_name: "Copa de Escocia", competition_country: "Scotland" },
      { competition: "Copa de Corea", country: "South-Korea" },
      { kind: "competition", label: "Supercopa de Italia", sublabel: "Italy" },
      { id: 111, name: "Première Ligue femenina", country: "France" },
    ] as never);
    setLocale("en");
    expect(nationsInWords(structuredClone(answer)).data.slice(0, 3)).toEqual([
      { id: 242, name: "Belgian Cup", country: "Belgium" },
      {
        id: 1,
        competition: { id: 196, name: "Spanish Super Cup", country: "Spain" },
        round: "Final",
      },
      { competition_name: "Scottish Cup", competition_country: "Scotland" },
    ] as never);
  });

  test("in a club's record, a player's seasons, the past meetings and the news, that say the country beside (UX-415)", () => {
    const row = (competition: string, competition_country: string | null) => ({
      competition,
      competition_country,
    });
    const answer = {
      records: {
        data: [row("Cup", "Belgium"), row("FA Cup", "Scotland"), row("Serie A", "Italy")],
      },
      lifetime: { data: { competition: null, competition_country: null, played: 9 } },
      seasons: {
        data: [{ ...row("Super Cup", "United-Arab-Emirates"), season: 2026, team: "Al Ain" }],
      },
      h2h: { data: [{ ...row("Copa Do Brasil", "Brazil"), home: "Flamengo", away: "Santos" }] },
      match: { ...row("League Cup", "Egypt"), home: "Zamalek SC", away: "Al Ahly" },
      older: { competition: "Super Cup" },
    };
    const said = nationsInWords(structuredClone(answer));
    expect(said.records.data.map((r) => r.competition)).toEqual([
      "Copa de Bélgica",
      "Copa de Escocia",
      "Serie A",
    ]);
    expect(said.lifetime).toEqual(answer.lifetime);
    expect(said.seasons.data[0]).toEqual({
      ...row("Supercopa de EAU", "United-Arab-Emirates"),
      season: 2026,
      team: "Al Ain",
    });
    expect(said.h2h.data[0]?.competition).toBe("Copa do Brasil");
    expect(said.match.competition).toBe("Copa de la Liga de Egipto");
    // an older API does not say the country: the noun stays as it came
    expect(said.older.competition).toBe("Super Cup");
  });

  test("in the seasons a club's statistics choose from, where the country is beside {id, name} (UX-468)", () => {
    const season = (id: number, name: string, country: string) => ({
      competition: { id, name },
      competition_season_id: id * 10,
      country,
      season: 2026,
    });
    const said = nationsInWords({
      available_competitions: [
        season(1, "Premier League", "England"),
        season(196, "Super Cup", "Spain"),
        season(108, "League Cup", "England"),
        season(197, "Friendlies Clubs", "World"),
      ],
    });
    expect(said.available_competitions.map((c) => c.competition.name)).toEqual([
      "Premier League",
      "Supercopa de España",
      "EFL Cup",
      "Amistosos de clubes",
    ]);
    // the country of a row that is not a competition's season is somebody's: a player's, a team's
    const player = { name: "M. Ødegaard", country: "Norway", competition: { id: 2, name: "Cup" } };
    expect(nationsInWords(structuredClone(player)).competition.name).toBe("Cup");
  });

  test("one with a name of its own keeps it, and so does the noun without its country", () => {
    const rows = [
      { name: "FA Cup", country: "England" },
      { name: "Serie A", country: "Italy" },
      { name: "Coupe de France", country: "France" },
      { competition: "Super Cup" },
      { name: "Belgrano", country: "Argentina" },
    ];
    expect(nationsInWords(structuredClone(rows))).toEqual(rows);
  });

  test("the continental ones under the name they have today", () => {
    expect(
      nationsInWords([
        { name: "UEFA Europa Conference League", country: "World" },
        { name: "CONCACAF Champions League", country: "World" },
        { competition: "UEFA Champions League Women" },
      ]),
    ).toEqual([
      { name: "UEFA Conference League", country: "World" },
      { name: "Copa de Campeones de la Concacaf", country: "World" },
      { competition: "Champions League femenina" },
    ]);
  });
});
