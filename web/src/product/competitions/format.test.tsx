/// <reference types="bun" />
/**
 * UX-392 «Formato»: how a competition is played in the reader's words - each phase by its name, where its places go on to, who takes the
 * places of the year, what tells level teams apart -, and nothing the regulation read does not say. The cases are the ones that read wrong
 * when the words of the two hundred competitions were read one by one on 22-dec-2026.
 */
import { afterAll, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type {
  CompetitionFormat,
  FormatPlace,
  FormatStep,
  FormatTable,
  FormatVia,
} from "@/lib/api/v1/types_competition_format";
import { setLocale } from "@/lib/i18n";
import { FormatTab } from "./FormatTab";
import {
  formatBlocks,
  formatNotes,
  formatSummary,
  formatTies,
  otherTables,
  sheetRows,
  type FormatBlock,
} from "./formatModel";
import { together } from "./formatPhases";
import { competitionTabs, hasFormat } from "./model";

beforeEach(() => setLocale("es"));
afterAll(() => setLocale("es"));

const at = (
  kind: FormatPlace["kind"],
  first: number,
  last = first,
  over: Partial<FormatPlace> = {},
): FormatPlace => ({
  kind,
  first,
  last,
  bottom: null,
  per_group: false,
  conditional: false,
  enters: null,
  to: null,
  ...over,
});
const bottom = (kind: FormatPlace["kind"], n: number) => ({
  ...at(kind, 0),
  first: null,
  last: null,
  bottom: n,
});
const table = (rounds: string[], over: Partial<FormatStep> = {}): FormatStep => ({
  kind: "league",
  stake: null,
  rounds,
  names: [],
  teams: 20,
  groups: null,
  group_size: null,
  matches: 38,
  twice: true,
  carries: false,
  halved: false,
  places: [],
  ties: [],
  ties_of_two: [],
  ties_live: [],
  h2h: null,
  h2h_up_to: null,
  legs: null,
  decides: [],
  first: null,
  last: null,
  now: false,
  venue: null,
  ...over,
});
const tie = (
  rounds: string[],
  legs: 1 | 2 | 3,
  stake: FormatStep["stake"] = "title",
  decides: string[] = [],
): FormatStep =>
  table(rounds, {
    kind: "knockout",
    stake,
    names: rounds.map(() => null),
    teams: null,
    matches: null,
    twice: false,
    legs,
    decides,
  });

const format = (steps: FormatStep[], over: Partial<CompetitionFormat> = {}): CompetitionFormat => ({
  version: "competition-format-v1",
  competition_id: 1,
  season: 2026,
  current_season: 2026,
  format: "league",
  legs: null,
  aggregate: null,
  text: null,
  organiser: "DIMAYOR",
  official: null,
  aka: [],
  confederation: null,
  division: null,
  reserves: null,
  points: { win: 3, draw: 1, loss: 0, shootout: 0 },
  tournaments: [{ name: "Liga 2026", steps, table: null }],
  tables: [],
  links: [],
  changes: [],
  source: {
    title: "Reglamento",
    publisher: "DIMAYOR",
    url: "https://www.dimayor.com.co/r.pdf",
    read_on: "2026-11-20",
  },
  documents: [],
  ...over,
});
const aTable = (kind: FormatTable["kind"], over: Partial<FormatTable> = {}): FormatTable => ({
  kind,
  seasons: 1,
  per_match: false,
  adds: null,
  halves: false,
  ties: [],
  ties_over: null,
  clubs: [],
  places: [],
  spots: [],
  ...over,
});
const final = (places: FormatPlace[]): FormatTable => aTable("final", { places });
/** A block as the page reads: its title, its phases and what their places give. */
const read = (blocks: FormatBlock[]) =>
  blocks.map((b) => [
    b.title,
    ...b.lines.map((l) =>
      [`${l.cup ? "*" : ""}${l.name}`, ...l.details, ...l.places.map((p) => p.text)].join(" | "),
    ),
    ...b.places.map((p) => p.text),
  ]);

describe("the phases and where their places go on to", () => {
  const apertura = [
    table(["Apertura"], {
      matches: 19,
      places: [at("next_phase", 1, 8, { enters: "Quarter-finals" })],
    }),
    tie(["Apertura - Quarter-finals"], 2),
    tie(["Apertura - Semi-finals"], 2),
    tie(["Apertura - Final"], 2),
  ];
  const clausura = [
    table(["Clausura"], {
      matches: 19,
      places: [at("next_phase", 1, 8, { enters: "Quadrangular" })],
    }),
    table(["Clausura - Quadrangular"], {
      kind: "groups",
      groups: 2,
      group_size: 4,
      matches: 6,
      places: [at("next_phase", 1, 1, { per_group: true, enters: "Final" })],
    }),
    tie(["Clausura - Final"], 2),
  ];
  const cup = { id: 98, name: "Copa Colombia", country: "Colombia" };
  const colombia = format([], {
    format: "split_season",
    aggregate: "annual_and_averages",
    tournaments: [
      { name: "Liga I 2026", steps: apertura, table: null },
      { name: "Liga II 2026", steps: clausura, table: null },
    ],
    tables: [
      aTable("year", {
        spots: [
          {
            kind: "continental",
            to: { id: 11, name: "CONMEBOL Libertadores", country: "World" },
            takers: [
              { source: "champion", places: 1, tournament: 0, cup: null },
              { source: "champion", places: 1, tournament: 1, cup: null },
              { source: "table_rank", places: 2, tournament: null, cup: null },
            ],
          },
          {
            kind: "continental",
            to: { id: 12, name: "CONMEBOL Sudamericana", country: "World" },
            takers: [
              { source: "cup_winner", places: 1, tournament: null, cup },
              { source: "table_rank", places: 1, tournament: null, cup: null },
            ],
          },
        ],
      }),
      aTable("average", { seasons: 3, places: [bottom("relegation", 2)] }),
    ],
  });

  test("Colombia: two tournaments, who takes the places of the year and who goes down", () => {
    expect(read(formatBlocks(colombia))).toEqual([
      [
        "Apertura",
        "Todos contra todos | 20 equipos | 19 partidos cada uno | 1.º a 8.º: cuartos de final",
        "Cuartos de final | Ida y vuelta",
        "Semifinales | Ida y vuelta",
        "*Final | Ida y vuelta",
      ],
      [
        "Clausura",
        "Todos contra todos | 20 equipos | 19 partidos cada uno | 1.º a 8.º: cuadrangulares",
        "Cuadrangulares | 2 grupos de 4 | 6 partidos cada uno | 1.º de cada grupo: final",
        "*Final | Ida y vuelta",
      ],
      [
        "Tabla del año",
        "CONMEBOL Libertadores: campeón del Apertura, campeón del Clausura y los 2 mejores sin plaza",
        "CONMEBOL Sudamericana: campeón de Copa Colombia y el mejor sin plaza",
      ],
      ["Promedio de 3 temporadas", "Los 2 últimos: descienden"],
    ]);
    // both tables are told: there is nothing left to say of them
    expect(otherTables(colombia)).toBeNull();
    expect(otherTables({ ...colombia, tables: colombia.tables.slice(0, 1) })).toBe(
      "También cuenta el promedio de varias temporadas.",
    );
    expect(otherTables({ ...colombia, tables: [] })).toBe(
      "También cuentan la tabla del año y el promedio de varias temporadas.",
    );
  });

  test("a league with promotion play-offs: they are their own block, and their final gives no champion", () => {
    const f = format([
      table(["Regular Season"], {
        teams: 24,
        matches: null,
        places: [
          at("champion", 1),
          at("promotion", 1, 2),
          at("playoff_place", 3, 8),
          at("relegation", 22, 24),
        ],
      }),
      tie(["Promotion Play-offs - Quarter-finals"], 1, "promotion"),
      tie(["Promotion Play-offs - Semi-finals"], 2, "promotion"),
      tie(["Promotion Play-offs - Final"], 1, "promotion"),
    ]);
    expect(read(formatBlocks(f))).toEqual([
      [
        null,
        "Todos contra todos | 24 equipos | 1.º: campeón | 1.º y 2.º: ascienden | 3.º a 8.º: play-offs de ascenso | 22.º a 24.º: descienden",
      ],
      [
        "Play-offs de ascenso",
        "Cuartos de final | Partido único",
        "Semifinales | Ida y vuelta",
        "Final | Partido único | El ganador asciende",
      ],
    ]);
  });

  test("a tie on its own is not «la final», whatever the provider calls it", () => {
    const f = format([
      table(["Regular Season"], { places: [at("relegation_playoff", 16)] }),
      tie(["Relegation Play-offs", "Final"], 2, "stay_up"),
    ]);
    expect(read(formatBlocks(f))[1]).toEqual([
      "Play-offs por la permanencia",
      "Eliminatoria | Ida y vuelta | El ganador juega en la división la próxima temporada",
    ]);
  });

  test("a second division whose third place plays a tie filed elsewhere still plays for promotion", () => {
    const f = format([table(["Regular Season"], { places: [at("playoff_place", 3)] })], {
      links: [{ via: "promotion", competition: { id: 4, name: "Bundesliga", country: "Germany" } }],
    });
    expect(read(formatBlocks(f))[0]?.[1]).toContain("3.º: play-offs de ascenso");
  });

  test("a league that splits: its halves by their name, and the places on the final table", () => {
    const f = format(
      [
        table(["Regular Season"], {
          teams: 12,
          matches: 22,
          places: [at("next_phase", 1, 6), at("next_phase", 7, 12)],
        }),
        table(["Championship Round", "Relegation Round"], {
          kind: "groups",
          teams: null,
          groups: 2,
          group_size: 6,
          matches: 10,
          carries: true,
        }),
        tie(["Conference League Play-offs - Semi-finals"], 1, "continental"),
        tie(["Conference League Play-offs - Final"], 2, "continental"),
      ],
      { format: "league_then_split" },
    );
    f.tournaments[0]!.table = final([
      at("champion", 1),
      at("playoff_place", 3, 5, { conditional: true }),
      at("relegation", 12),
    ]);
    expect(read(formatBlocks(f))).toEqual([
      [
        null,
        "Todos contra todos | 12 equipos | 22 partidos cada uno | 1.º a 6.º: grupo por el título | 7.º a 12.º: grupo por la permanencia",
        "Grupo por el título y grupo por la permanencia | 2 grupos de 6 | 10 partidos cada uno | Se mantienen los puntos",
        "Tabla final | Suma todas las fases | 1.º: campeón | 3.º a 5.º: play-offs por una plaza internacional, con condiciones | 12.º: desciende",
      ],
      [
        "Play-offs por una plaza internacional",
        "Semifinales | Partido único",
        "Final | Ida y vuelta | El ganador se lleva la plaza",
      ],
    ]);
    expect(formatNotes(f)).toEqual([
      "La victoria da 3 puntos y el empate, 1.",
      "Con condiciones: depende de otros resultados o de requisitos del reglamento.",
    ]);
  });

  test("the semi-finals of a play-off for something else are that play-off (Czech Liga, 7.º a 10.º)", () => {
    const f = format([
      table(["Regular Season"], { places: [at("next_phase", 7, 10, { enters: "Semi-finals" })] }),
      table(["Championship Group"], { carries: true }),
      tie(["Placement Group - Semi-finals"], 2, "continental"),
      tie(["Placement Group - Final"], 2, "continental"),
    ]);
    expect(read(formatBlocks(f))[0]?.[1]).toContain(
      "7.º a 10.º: play-offs por una plaza internacional",
    );
  });

  test("the UEFA's league phase: the qualifiers' play-offs and the ones after it", () => {
    const f = format(
      [
        tie(
          ["1st Qualifying Round", "2nd Qualifying Round", "3rd Qualifying Round", "Play-offs"],
          2,
        ),
        table(["League Stage"], {
          kind: "league_phase",
          teams: 36,
          matches: 8,
          places: [
            at("next_phase", 1, 8, { enters: "Round of 16" }),
            at("playoff_place", 9, 24, { enters: "Play-offs" }),
            at("eliminated", 25, 36),
          ],
        }),
        tie(
          [
            "Knockout Round Play-offs",
            "Round of 32",
            "Round of 16",
            "Quarter-finals",
            "Semi-finals",
          ],
          2,
        ),
        tie(["Final"], 1),
      ],
      { format: "league_phase_then_knockout" },
    );
    expect(read(formatBlocks(f))[0]).toEqual([
      null,
      "Rondas previas 1 a 3 y play-offs | Ida y vuelta",
      "Fase liga | 36 equipos | 8 partidos cada uno | 1.º a 8.º: octavos de final | 9.º a 24.º: play-offs | 25.º a 36.º: eliminados",
      "Play-offs, octavos, cuartos y semifinales | Ida y vuelta",
      "*Final | Partido único",
    ]);
  });

  test("the round comes from the regulation: a group's first is not a round ahead of its best second", () => {
    const f = format([
      table(["Group Stage"], {
        kind: "groups",
        groups: 6,
        group_size: 4,
        matches: 3,
        places: [
          at("next_phase", 1, 2, { per_group: true, enters: "Round of 16" }),
          at("next_phase", 3, 3, { per_group: true, enters: "Round of 16", conditional: true }),
        ],
      }),
      tie(["Round of 16"], 1),
      tie(["Quarter-finals"], 1),
      tie(["Semi-finals"], 1),
      tie(["Final"], 1),
    ]);
    expect(read(formatBlocks(f))[0]?.[1]).toBe(
      "Fase de grupos | 6 grupos de 4 | 3 partidos cada uno | 1.º y 2.º de cada grupo: octavos de final | 3.º de cada grupo: octavos de final, con condiciones",
    );
  });

  test("when the regulation calls the round another way, the best of the table wait for the others", () => {
    // the A-League's «Finals Series elimination finals»; 26 matches among 12 teams are not everyone against everyone
    const f = format([
      table(["Regular Season"], {
        teams: 12,
        matches: 26,
        places: [at("next_phase", 1, 2), at("next_phase", 3, 6)],
      }),
      tie(["Quarter-finals"], 1),
      tie(["Semi-finals"], 2),
      tie(["Final"], 1),
    ]);
    expect(read(formatBlocks(f))[0]?.[1]).toBe(
      "Fase regular | 12 equipos | 26 partidos cada uno | 1.º y 2.º: semifinales | 3.º a 6.º: cuartos de final",
    );
  });

  test("the rounds nobody read are said to be missing", () => {
    const f = format([tie(["Round of 32"], 1)], { format: "knockout" });
    expect(read(formatBlocks(f))[0]).toEqual([
      null,
      "Dieciseisavos de final | Partido único",
      "*Las rondas hasta la final | Cómo se juega no se ha leído todavía",
    ]);
    const semis = format([tie(["Quarter-finals", "Semi-finals"], 1)], { format: "knockout" });
    expect(read(formatBlocks(semis))[0]?.[2]).toBe("*Final | Cómo se juega no se ha leído todavía");
  });
});

describe("the places", () => {
  const ucl = { id: 9, name: "UEFA Champions League", country: "World" };
  const uecl = { id: 848, name: "UEFA Conference League", country: "World" };

  test("from the first to the last; equal runs are one, and what the same places give twice is one line", () => {
    const f = format([
      table(["Regular Season"], {
        places: [
          at("champion", 1),
          at("continental", 1, 1, { to: ucl, conditional: true }),
          at("continental", 4, 4, { to: uecl, conditional: true }),
          at("continental", 5, 5, { to: uecl, conditional: true }),
          at("continental", 2, 2, { to: ucl, enters: "Qualifying Rounds", conditional: true }),
          bottom("relegation", 3),
        ],
      }),
    ]);
    expect(formatBlocks(f)[0]?.lines[0]?.places).toEqual([
      { tone: "up", text: "1.º: campeón · UEFA Champions League" },
      { tone: "up", text: "2.º: UEFA Champions League, rondas previas" },
      { tone: "up", text: "4.º y 5.º: UEFA Conference League" },
      { tone: "down", text: "Los 3 últimos: descienden" },
    ]);
    // an international place moves with the cup: said once, not on every line
    expect(formatNotes(f)).toEqual([
      "La victoria da 3 puntos y el empate, 1.",
      "Las plazas internacionales pueden moverse de puesto: dependen también de otros resultados y de los requisitos de cada club.",
    ]);
    // a cup of ties alone gives no points
    expect(formatNotes(format([tie(["Final"], 1)]))).toEqual([]);
  });

  test("a condition is said once when it is of everything the places give", () => {
    const f = format([
      table(["League C"], {
        kind: "groups",
        groups: 3,
        group_size: 3,
        matches: 4,
        places: [
          at("promotion", 1),
          at("promotion", 2, 2, { conditional: true }),
          at("next_phase", 2, 2, { conditional: true, enters: "Finals" }),
        ],
      }),
    ]);
    expect(formatBlocks(f)[0]?.lines[0]?.places.map((p) => p.text)).toEqual([
      "1.º: asciende",
      "2.º: asciende · finales, con condiciones",
    ]);
    const one = format([
      table(["Regular Season"], {
        places: [at("champion", 1), at("promotion", 1, 1, { conditional: true })],
      }),
    ]);
    expect(formatBlocks(one)[0]?.lines[0]?.places[0]?.text).toBe(
      "1.º: campeón · asciende, con condiciones",
    );
  });

  test("in English, with its ordinals", () => {
    setLocale("en");
    const f = format([
      table(["Regular Season"], {
        places: [at("champion", 1), at("promotion", 2, 3), at("relegation", 21, 24)],
      }),
    ]);
    expect(formatBlocks(f)[0]?.lines[0]?.places.map((p) => p.text)).toEqual([
      "1st: champion",
      "2nd and 3rd: promoted",
      "21st to 24th: relegated",
    ]);
  });
});

describe("the rounds of a cup in one name", () => {
  test("a long run by its first and its last, the final apart", () => {
    expect(together(["Round of 64", "Round of 32", "Round of 16", "Quarter-finals"])).toBe(
      "De 1/32 a cuartos de final",
    );
    expect(
      together([
        "Round of 128",
        "Round of 64",
        "Round of 32",
        "Round of 16",
        "Quarter-finals",
        "Semi-finals",
      ]),
    ).toBe("De 1/64 de final a semifinales");
    expect(together(["Round of 16", "Quarter-finals", "Semi-finals", "Final"])).toBe(
      "Octavos, cuartos, semifinales y final",
    );
  });

  test("the numbered ones together, and no replay beside them", () => {
    expect(
      together([
        "1st Round Qualifying",
        "1st Round Qualifying Replays",
        "2nd Round Qualifying",
        "Round of 32",
      ]),
    ).toBe("Rondas previas 1 y 2 y dieciseisavos");
    expect(together(["1st Round", "2nd Round", "3rd Round", "Round of 16"])).toBe(
      "Rondas 1 a 3 y octavos",
    );
    expect(together(["1st Round Qualifying Replays"])).toBe("Ronda previa 1 · desempate");
  });

  test("a cup of many rounds played alike is two lines", () => {
    const rounds = ["Round of 128", "Round of 64", "Round of 32", "Round of 16", "Quarter-finals"];
    const f = format(
      [...rounds.map((r) => tie([r], 1)), tie(["Semi-finals"], 2), tie(["Final"], 1)],
      {
        format: "knockout",
      },
    );
    expect(read(formatBlocks(f))[0]).toEqual([
      null,
      "De 1/64 a cuartos de final | Partido único",
      "Semifinales | Ida y vuelta",
      "*Final | Partido único",
    ]);
  });
});

describe("level teams and level ties", () => {
  const LIGA = ["goal_difference", "goals_for", "lots"];

  test("a later table with the same criteria says so, and one of the phase before too", () => {
    const f = format([
      table(["Apertura"], { ties: LIGA }),
      table(["Apertura - Quadrangular"], {
        kind: "groups",
        groups: 2,
        group_size: 4,
        ties: ["seed_priority", "goal_difference", "goals_for", "prior_phase_rank"],
      }),
      table(["Relegation Group"], {
        ties: ["goal_difference:earlier", "goals_for:earlier", "lots"],
      }),
    ]);
    expect(formatTies(f)).toEqual([
      {
        title: "En la tabla, con los mismos puntos",
        lists: [{ title: null, items: ["Diferencia de gol", "Goles a favor", "Sorteo"] }],
        notes: [],
      },
      {
        title: "Cuadrangulares",
        lists: [
          {
            title: null,
            items: [
              "Ser cabeza de grupo: 1.º o 2.º de la fase anterior",
              "Los mismos criterios de la tabla",
              "Mejor puesto en la fase anterior",
            ],
          },
        ],
        notes: [],
      },
      {
        title: "Grupo por la permanencia",
        lists: [
          {
            title: null,
            items: ["Los mismos criterios de la tabla, en la fase anterior", "Sorteo"],
          },
        ],
        notes: [],
      },
    ]);
  });

  test("two teams and three or more can have another list", () => {
    const f = format([
      table(["Regular Season"], {
        ties: ["h2h_points", "lots"],
        ties_of_two: ["h2h_goal_difference"],
      }),
    ]);
    expect(formatTies(f)[0]?.lists.map((l) => l.title)).toEqual([
      "Entre dos equipos",
      "Entre tres o más",
    ]);
  });

  test("a tie by how it is played, or by its rounds when two rules are played alike", () => {
    const uefa = format([
      tie(["Semi-finals"], 2, "title", ["aggregate", "extra_time", "penalties"]),
      tie(["Final"], 1, "title", ["extra_time", "penalties"]),
    ]);
    expect(formatTies(uefa)[0]).toEqual({
      title: "En una eliminatoria",
      lists: [
        { title: "Ida y vuelta", items: ["Marcador global", "Tiempo extra", "Penaltis"] },
        { title: "Partido único", items: ["Tiempo extra", "Penaltis"] },
      ],
      notes: [],
    });
    const trophy = format([
      tie(["Quarter-finals", "Semi-finals"], 1, "title", ["penalties"]),
      tie(["Final"], 1, "title", ["extra_time", "penalties"]),
    ]);
    expect(formatTies(trophy)[0]?.lists).toEqual([
      { title: "Cuartos y semifinales", items: ["Penaltis, sin tiempo extra"] },
      { title: "Final", items: ["Tiempo extra", "Penaltis"] },
    ]);
    const one = format([tie(["Final"], 1, "title", ["penalties"])]);
    expect(formatTies(one)[0]?.lists[0]?.title).toBeNull();
  });
});

describe("without a regulation", () => {
  const sheet = format([], {
    season: null,
    tournaments: [],
    points: null,
    format: "league_then_playoffs",
    legs: "single",
    text: "octavos, cuartos y final a partido único",
    source: { title: null, publisher: "AUF", url: "https://www.auf.org.uy/", read_on: null },
  });

  test("the sheet's format and its sentence, which is only in Spanish", () => {
    expect(formatSummary(sheet, false)).toEqual({
      title: "Todos contra todos y fase final",
      text: "Octavos, cuartos y final a partido único",
    });
    setLocale("en");
    expect(formatSummary(sheet, false)?.text).not.toContain("cuartos");
  });

  test("a super cup is one tie, unless its sentence says otherwise", () => {
    const recopa = { ...sheet, format: "knockout", legs: "two_legged" as const, text: null };
    expect(formatSummary(recopa, true)).toEqual({ title: "Eliminatoria", text: "A ida y vuelta" });
    expect(formatSummary({ ...recopa, text: "Semifinales y final" }, true)?.title).toBe(
      "Eliminatorias",
    );
    expect(formatSummary({ ...recopa, format: "single_match" }, true)?.text).toBeNull();
  });
});

describe("the tab", () => {
  async function html(data: CompetitionFormat): Promise<string> {
    const router = createRouter({
      routeTree: createRootRoute({ component: () => <FormatTab data={data} /> }),
      history: createMemoryHistory({ initialEntries: ["/competitions/16"] }),
    });
    await router.load();
    return renderToStaticMarkup(<RouterProvider router={router} />);
  }

  test("it goes after the leaders, and is not there for the friendlies", () => {
    const has = { recap: false, table: true, outlook: false, leaders: true };
    expect(competitionTabs({ ...has, format: true })).toEqual([
      "table",
      "calendar",
      "leaders",
      "format",
    ]);
    expect(competitionTabs({ ...has, format: false })).not.toContain("format");
    expect(hasFormat(format([], { format: "friendlies", tournaments: [] }))).toBe(false);
    expect(hasFormat(format([], { format: null, tournaments: [] }))).toBe(false);
    expect(hasFormat(null)).toBe(false);
    expect(hasFormat(format([table(["Regular Season"])]))).toBe(true);
  });

  test("what it leads to: a link to a followed competition, the name alone of another", async () => {
    const out = await html(
      format([table(["Regular Season"], { ties: ["lots"] })], {
        links: [
          { via: "relegation", competition: { id: 50, name: "Primera B", country: "Colombia" } },
          { via: "winner", competition: { id: null, name: "Campeones Cup", country: null } },
        ],
      }),
    );
    expect(out).toContain('href="/competitions/50"');
    expect(out).toMatch(/<span[^>]*>Campeones Cup<\/span>/);
    expect(out.indexOf("Su campeón juega")).toBeLessThan(out.indexOf("Se desciende a"));
    expect(out).toContain("<p>Según su reglamento de 2026, leído el 20 nov 2026.</p>");
    expect(out).toContain("Organiza</dt>");
  });

  test("what it leads to and PrediGol does not follow goes by its name in the page's language (UX-556)", async () => {
    const to = (via: FormatVia, name: string) => ({
      via,
      competition: { id: null, name, country: null },
    });
    const data = format([table(["Regular Season"])], {
      links: [
        to("winner", "Algerian Super Cup"),
        to("winner", "Superpuchar Polski"),
        to("qualification", "UEFA Women's Europa Cup"),
        to("relegation", "Cypriot Second Division"),
        to("relegation", "Regionalliga"),
      ],
    });
    const es = await html(data);
    for (const name of [
      "Supercopa de Argelia",
      "Supercopa de Polonia",
      "Copa de Europa femenina de la UEFA",
      "Segunda División",
      "Regionalliga",
    ])
      expect(es).toContain(`>${name}</span>`);
    setLocale("en");
    const en = await html(data);
    expect(en).toContain(">Algerian Super Cup</span>");
    expect(en).toContain(">Polish Super Cup</span>");
  });

  test("a season opened before its regulation is read says so, and its changes are still to come", async () => {
    const out = await html(
      format([table(["Regular Season"])], {
        current_season: 2027,
        changes: [
          { season: 2026, text: "Play-offs de ocho.", official: true, url: null },
          {
            season: 2027,
            text: "Vuelven los clásicos.",
            official: false,
            url: "https://www.deportesrcn.com/x",
          },
        ],
      }),
    );
    expect(out).toContain("el de 2027 todavía no se ha leído");
    expect(out).toContain("Qué cambió en 2026");
    expect(out).toContain("Qué cambia en 2027");
    expect(out).toContain("Según la prensa");
    expect(out).toContain("deportesrcn.com");
    expect(out.match(/Según la prensa/g)).toHaveLength(1);
  });

  test("on an English page, what changes and the other documents in English; in Spanish, and saying so, where there is no other (UX-553)", async () => {
    const data = format([table(["Regular Season"])], {
      changes: [
        {
          season: 2026,
          text: "Pasa de 20 a 18 clubes.",
          text_en: "It goes from 20 clubs to 18.",
          official: true,
          url: null,
        },
        { season: 2027, text: "Vuelven los clásicos.", official: true, url: null },
      ],
      documents: [
        {
          title: "Calendario de la temporada",
          title_en: "Calendar of the season",
          publisher: "Liga",
          url: "https://liga.example/c.pdf",
          read_on: null,
        },
      ],
    });
    const es = await html(data);
    expect(es).toContain("Pasa de 20 a 18 clubes.");
    expect(es).toContain("Calendario de la temporada");
    expect(es).not.toContain("(en español)");
    setLocale("en");
    const en = await html(data);
    expect(en).toContain("What changed in 2026</");
    expect(en).toContain("It goes from 20 clubs to 18.");
    expect(en).toContain("Calendar of the season");
    expect(en).not.toContain("20 a 18");
    expect(en.match(/lang="es"/g)).toHaveLength(1);
    expect(en).toContain("(in Spanish)");
  });

  test("with only the sheet: its page as the source, and no list of tie-breakers", async () => {
    const out = await html(
      format([], {
        season: null,
        tournaments: [],
        points: null,
        format: "knockout",
        legs: "single",
        organiser: "AUF",
        source: { title: null, publisher: "AUF", url: "https://www.auf.org.uy/a", read_on: null },
      }),
    );
    expect(out).toContain("auf.org.uy");
    expect(out).toContain("Organiza");
    expect(out).toContain("AUF");
    expect(out).not.toContain("Si hay empate");
    expect(out).not.toContain("reglamento");
  });

  test("the days of each phase, the one being played, the sheet and the other documents", async () => {
    const out = await html(
      format(
        [
          table(["Regular Season"], {
            first: "2026-08-15T19:00:00Z",
            last: "2027-05-23T15:00:00Z",
            now: true,
          }),
        ],
        {
          official: "Categoría Primera A",
          aka: ["Liga BetPlay", "Liga colombiana"],
          confederation: "CONMEBOL",
          division: 1,
          reserves: "barred",
          documents: [
            {
              title: "Circular de cupos",
              publisher: "DIMAYOR",
              url: "https://www.dimayor.com.co/c.pdf",
              read_on: "2026-12-01",
            },
          ],
        },
      ),
    );
    expect(out).toContain("Se juega ahora");
    expect(out).toContain("15 ago 2026 – 23 may 2027");
    expect(out).toContain("La competición");
    expect(out).toContain("Liga BetPlay, Liga colombiana");
    expect(out).toContain("1.ª división");
    expect(out).not.toContain("Filiales"); // of a first division it needs no telling
    expect(out).toContain("Otro documento leído");
    expect(out).toContain("DIMAYOR · leído el 1 dic 2026");
  });

  test("who meets whom and who is at home (UX-406)", async () => {
    const semi = { ...tie(["Semi-finals"], 2), pairing: "draw", home: "higher_seed" } as const;
    const out = await html(format([semi, tie(["Final"], 2)]));
    expect(out).toContain("Ida y vuelta · Cruces por sorteo");
    expect(out.match(/data-testid="format-home"/g)).toHaveLength(1);
    expect(out).toContain("La vuelta, en casa del mejor clasificado");
  });
});

describe("the days a phase is played on", () => {
  const today = new Date("2026-12-22T12:00:00Z");
  const days = (first: string, last: string) =>
    formatBlocks(format([table(["Regular Season"], { first, last })]), today)[0]?.lines[0]?.when;

  test("without the year when it is this one, with it when it is not", () => {
    expect(days("2026-01-24T20:00:00Z", "2026-05-17T20:00:00Z")).toBe("24 ene – 17 may");
    expect(days("2026-08-15T12:00:00Z", "2027-05-23T12:00:00Z")).toBe("15 ago 2026 – 23 may 2027");
    expect(days("2025-01-24T20:00:00Z", "2025-05-17T20:00:00Z")).toBe("24 ene – 17 may 2025");
    expect(days("2026-06-14T20:00:00Z", "2026-06-14T22:00:00Z")).toBe("14 jun");
  });

  test("a single final says its ground, with the city once", () => {
    const final = tie(["Final"], 1);
    const day = { first: "2026-06-05T19:00:00Z", last: "2026-06-05T19:00:00Z" };
    const at = (venue: FormatStep["venue"]) =>
      formatBlocks(format([{ ...final, ...day, venue }]), today)[0]?.lines[0]?.when;
    expect(at({ name: "Puskás Aréna", city: "Budapest" })).toBe("5 jun · Puskás Aréna, Budapest");
    expect(at({ name: "Morumbi", city: "São Paulo, São Paulo" })).toBe(
      "5 jun · Morumbi, São Paulo",
    );
    expect(at(null)).toBe("5 jun");
  });

  test("a phase the calendar has no match of says no day, and several rounds in one line say the whole run", () => {
    const cup = format(
      [
        tie(["Round of 64"], 1),
        tie(["Round of 32"], 1, "title", []),
        tie(["Round of 16"], 1),
        tie(["Quarter-finals"], 1),
        tie(["Semi-finals"], 1),
        tie(["3rd Place Final"], 1),
        tie(["Final"], 1),
      ].map((s, i) =>
        i < 2
          ? { ...s, first: `2026-0${i + 2}-10T20:00:00Z`, last: `2026-0${i + 2}-12T20:00:00Z` }
          : s,
      ),
    );
    const [early, final] = formatBlocks(cup, today)[0]?.lines ?? [];
    expect(early?.when).toBe("10 feb – 12 mar");
    expect(final?.when).toBeNull();
    expect(early?.now).toBe(false);
  });
});

describe("the fine print of the tables", () => {
  test("while the phase is played, and when the matches between the level teams count", () => {
    const f = format([
      table(["Regular Season"], {
        ties: [
          "h2h_points",
          "h2h_goal_difference:h2h_complete",
          "goal_difference",
          "playoff:complete",
        ],
        ties_live: ["goal_difference", "goals_for"],
        h2h: "all_played",
        h2h_up_to: 2,
      }),
    ]);
    expect(formatTies(f)).toEqual([
      {
        title: "En la tabla, con los mismos puntos",
        lists: [
          {
            title: "Al terminar la fase",
            items: [
              "Puntos entre los empatados",
              "Diferencia de gol entre ellos, cuando ya han jugado entre sí todos sus partidos",
              "Diferencia de gol",
              "Partido de desempate, al terminar la fase",
            ],
          },
          { title: "Mientras se juega la fase", items: ["Diferencia de gol", "Goles a favor"] },
        ],
        notes: [
          "Los partidos entre los empatados cuentan cuando ya se han jugado todos.",
          "Los partidos entre los empatados solo cuentan si empatan 2 equipos como mucho.",
        ],
      },
    ]);
  });

  test("an average says what it counts, for whom, and how its ties are broken", () => {
    const LIGA = ["goal_difference", "goals_for", "lots"];
    const f = format([table(["Apertura"], { ties: LIGA })], {
      tables: [
        aTable("year", { adds: "everything", ties: LIGA }),
        aTable("average", {
          seasons: 3,
          per_match: true,
          adds: "first",
          ties: ["points", "goal_difference", "goals_for", "playoff"],
          ties_over: "season",
          clubs: [
            { name: "Jaguares FC", seasons: [2026] },
            { name: "Cúcuta Deportivo", seasons: [2026] },
            { name: "Llaneros FC", seasons: [2025, 2026] },
            { name: "Millonarios", seasons: [2024, 2025, 2026] },
          ],
          places: [bottom("relegation", 2)],
        }),
      ],
    });
    const [, year, average] = formatBlocks(f);
    expect(year?.details).toEqual(["Suma todos los partidos, también los de las eliminatorias"]);
    expect(average?.details).toEqual([
      "Puntos por partido",
      "Solo cuenta la primera fase de cada torneo",
    ]);
    expect(average?.after).toEqual([
      "Promedio solo desde 2026: Jaguares FC y Cúcuta Deportivo",
      "Promedio solo desde 2025: Llaneros FC",
    ]);
    // the table of the year is ranked as the season's: said once; the average has its own list
    expect(formatTies(f).map((o) => o.title)).toEqual([
      "En la tabla, con los mismos puntos",
      "En el promedio",
    ]);
    expect(formatTies(f)[1]?.lists).toEqual([
      {
        title: "Con los partidos de esta temporada",
        items: ["Puntos", "Los mismos criterios de la tabla", "Partido de desempate"],
      },
    ]);
  });

  test("the final table of a league that splits says its groups keep their places", () => {
    const f = format([table(["Regular Season"]), table(["Championship Group"])], {
      tournaments: [
        {
          name: "Liga",
          steps: [table(["Regular Season"]), table(["Championship Group"], { carries: true })],
          table: aTable("final", { halves: true, places: [at("champion", 1)] }),
        },
      ],
    });
    const last = formatBlocks(f)[0]?.lines.at(-1);
    expect(last?.details).toEqual(["Suma todas las fases", "Cada grupo conserva sus puestos"]);
  });

  test("a tie whose rule nobody read says so", () => {
    const f = format([
      tie(["Round of 16"], 1, "title", ["extra_time", "penalties"]),
      tie(["Quarter-finals"], 1),
    ]);
    expect(formatTies(f)[0]?.lists).toEqual([
      { title: "Octavos de final", items: ["Tiempo extra", "Penaltis"] },
      {
        title: "Cuartos de final",
        items: [],
        note: "El reglamento leído no dice cómo se decide.",
      },
    ]);
  });
});

describe("a round as the header of its matches calls it (IA-504)", () => {
  const called = (es: string) => ({ es, en: es });
  const lines = (f: CompetitionFormat) =>
    formatBlocks(f).map((b) => [b.title, ...b.lines.map((l) => l.name)]);

  test("the name the rules give, unless it only adds what the title of the block says", () => {
    const f = format([
      table(["Regular Season"]),
      {
        ...tie(["Quarter-finals"], 1, "promotion"),
        names: [called("Ronda previa del playoff de ascenso")],
      },
      {
        ...tie(["Semi-finals"], 1, "promotion"),
        names: [called("Semifinales del playoff de ascenso")],
      },
      { ...tie(["Final"], 1, "promotion"), names: [called("Final del playoff de ascenso")] },
    ]);
    expect(lines(f)[1]).toEqual([
      "Play-offs de ascenso",
      "Ronda previa del playoff de ascenso",
      "Semifinales",
      "Final",
    ]);
  });

  test("two labels of the same round have one name; a line of several rounds keeps its own", () => {
    const cup = format([
      {
        ...tie(["Play-offs", "Preliminary Round"], 2),
        names: [called("Fase 1B"), called("Fase 1B")],
      },
      { ...tie(["Round of 16", "Quarter-finals"], 2), names: [called("Otra cosa"), null] },
      { ...tie(["Final"], 1), names: [called("Gran Final")] },
    ]);
    expect(lines(cup)[0]).toEqual([null, "Fase 1B", "Octavos y cuartos", "Gran Final"]);
    setLocale("en");
    const en = format([{ ...tie(["Final"], 1), names: [{ es: "Gran Final", en: "Grand Final" }] }]);
    expect(lines(en)[0]).toEqual([null, "Grand Final"]);
  });

  test("a tie alone in its block stays a tie: the title of the block says what it is", () => {
    const f = format([
      table(["Regular Season"]),
      { ...tie(["Promotion Play-offs"], 2, "promotion"), names: [called("Playoff de ascenso")] },
    ]);
    expect(lines(f)[1]).toEqual(["Play-offs de ascenso", "Eliminatoria"]);
  });
});

describe("who meets whom, and who is at home (UX-406, IA-528)", () => {
  const line = (step: FormatStep, i = 0) => formatBlocks(format([step]))[0]?.lines[i];
  const cup = (over: Partial<FormatStep>, legs: 1 | 2 | 3 = 2) => ({
    ...tie(["Quarter-finals"], legs),
    ...over,
  });

  test("beside the matches of the tie, and the side at home on its own line", () => {
    const a = line(cup({ pairing: "draw", home: "higher_seed" }));
    expect(a?.details).toEqual(["Ida y vuelta", "Cruces por sorteo"]);
    expect(a?.home).toBe("La vuelta, en casa del mejor clasificado");
    const b = line(cup({ pairing: "by_rank", home: "lower_division" }, 1));
    expect(b?.details).toEqual(["Partido único", "Cruces según el puesto"]);
    expect(b?.home).toBe("En casa del equipo de la división inferior");
    setLocale("en");
    expect(line(cup({ pairing: "bracket", home: "draw" }))?.home).toBe(
      "The draw decides who hosts the second leg",
    );
  });

  test("what nobody read is not said, nor by an API that does not send it yet", () => {
    for (const step of [cup({}), cup({ pairing: null, home: null })]) {
      expect(line(step)?.details).toEqual(["Ida y vuelta"]);
      expect(line(step)?.home).toBeNull();
    }
  });

  test("a single tie says no «cruces»; a best of three, nobody's home", () => {
    expect(line(cup({ teams: 2, pairing: "by_rank" }))?.details).toEqual(["Ida y vuelta"]);
    expect(line(cup({ home: "higher_seed" }, 3))?.home).toBeNull();
  });

  test("the organisers choose the ground of a final until the calendar has it", () => {
    const final = { ...tie(["Final"], 1), home: "neutral" as const };
    expect(line(final)?.home).toBe("La organización define la sede");
    expect(line({ ...final, venue: { name: "Puskás Aréna", city: "Budapest" } })?.home).toBeNull();
  });

  test("a line of several rounds says only what all of them share", () => {
    const rounds = ["Round of 64", "Round of 32", "Round of 16", "Quarter-finals", "Semi-finals"];
    const steps = (homes: ReadonlyArray<NonNullable<FormatStep["home"]> | null>) =>
      formatBlocks(
        format([
          ...rounds.map((r, i) => ({
            ...tie([r], 1),
            pairing: "draw" as const,
            home: homes[i] ?? null,
          })),
          tie(["Final"], 1),
        ]),
      )[0]?.lines[0];
    const same = steps(rounds.map(() => "draw"));
    expect(same?.details).toEqual(["Partido único", "Cruces por sorteo"]);
    expect(same?.home).toBe("El sorteo define quién es local");
    expect(steps(["lower_division", "draw", "draw", "draw", "draw"])?.home).toBeNull();
    expect(steps(["draw", "draw", null, "draw", "draw"])?.home).toBeNull();
  });
});

describe("the competition's sheet", () => {
  test("only what it has; reserve sides where it is not a first division", () => {
    expect(sheetRows(format([], { organiser: null }))).toEqual([]);
    const second = format([], {
      official: "LaLiga Hypermotion",
      aka: [],
      confederation: "UEFA",
      division: 2,
      reserves: "allowed",
    });
    expect(sheetRows(second)).toEqual([
      { label: "Nombre oficial", value: "LaLiga Hypermotion" },
      { label: "Organiza", value: "DIMAYOR" },
      { label: "Confederación", value: "UEFA" },
      { label: "Nivel", value: "2.ª división" },
      { label: "Filiales", value: "Pueden jugarla" },
    ]);
    setLocale("en");
    expect(sheetRows(second).at(-1)).toEqual({ label: "Reserve teams", value: "May play in it" });
    expect(sheetRows(second).at(-2)?.value).toBe("Tier 2");
  });
});
